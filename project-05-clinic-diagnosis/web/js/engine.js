(function (root) {
  function options(kb, term) {
    if (typeof term === "string") return [term];
    if (term.any) return term.any.slice();
    if (term.any_graph) {
      const [s, p] = term.any_graph;
      return kb.graph.filter(t => t[0] === s && t[1] === p).map(t => t[2]);
    }
    throw new Error("unknown premise");
  }

  function product(lists) {
    return lists.reduce((acc, list) => {
      const out = [];
      acc.forEach(a => list.forEach(x => out.push(a.concat([x]))));
      return out;
    }, [[]]);
  }

  function toHorn(kb) {
    const clauses = [];
    kb.rules.forEach(rule => {
      product(rule.if.map(t => options(kb, t))).forEach(combo => {
        clauses.push({ rule: rule.id, premises: Array.from(new Set(combo)), conclusion: rule.then });
      });
    });
    return clauses;
  }

  function forwardChain(clauses, facts) {
    const count = clauses.map(c => c.premises.length);
    const uses = {};
    clauses.forEach((c, i) => c.premises.forEach(p => (uses[p] = uses[p] || []).push(i)));
    const inferred = new Set();
    const derivedBy = {};
    const trace = [];
    const agenda = Array.from(facts).sort();
    while (agenda.length) {
      const p = agenda.shift();
      if (inferred.has(p)) continue;
      inferred.add(p);
      (uses[p] || []).forEach(i => {
        count[i] -= 1;
        if (count[i] === 0) {
          const c = clauses[i];
          if (!inferred.has(c.conclusion) && !derivedBy[c.conclusion]) {
            derivedBy[c.conclusion] = c;
            trace.push(c);
          }
          agenda.push(c.conclusion);
        }
      });
    }
    return { known: inferred, derivedBy, trace };
  }

  function backwardChain(clauses, facts, goal, seen) {
    seen = seen || new Set();
    if (facts.has(goal)) return { fact: goal, given: true };
    if (seen.has(goal)) return null;
    const next = new Set(seen);
    next.add(goal);
    for (const c of clauses) {
      if (c.conclusion !== goal) continue;
      const parts = [];
      let ok = true;
      for (const p of c.premises) {
        const proof = backwardChain(clauses, facts, p, next);
        if (!proof) { ok = false; break; }
        parts.push(proof);
      }
      if (ok) return { fact: goal, rule: c.rule, because: parts };
    }
    return null;
  }

  function leaves(proof) {
    if (proof.given) return [proof.fact];
    const out = [];
    proof.because.forEach(part => leaves(part).forEach(l => { if (!out.includes(l)) out.push(l); }));
    return out;
  }

  function rulesUsed(proof) {
    if (proof.given) return [];
    const out = [proof.rule];
    proof.because.forEach(part => rulesUsed(part).forEach(r => { if (!out.includes(r)) out.push(r); }));
    return out;
  }

  function missingFor(clauses, known, goal) {
    let best = null;
    clauses.forEach(c => {
      if (c.conclusion !== goal) return;
      const gap = c.premises.filter(p => !known.has(p));
      if (!best || gap.length < best[1].length) best = [c.rule, gap];
    });
    return best;
  }

  function key(state) { return Array.from(state).sort().join("|"); }

  function plan(actions, init, goals, maxDepth) {
    maxDepth = maxDepth || 10;
    const done = s => goals.every(g => s.has(g));
    const start = new Set(init);
    if (done(start)) return [];
    const frontier = [[start, []]];
    const seen = new Set([key(start)]);
    while (frontier.length) {
      const [state, steps] = frontier.shift();
      if (steps.length >= maxDepth) continue;
      for (const a of actions) {
        if (!a.pre.every(p => state.has(p))) continue;
        const nxt = new Set(state);
        a.del.forEach(d => nxt.delete(d));
        a.add.forEach(x => nxt.add(x));
        const k = key(nxt);
        if (seen.has(k)) continue;
        const path = steps.concat([a]);
        if (done(nxt)) return path;
        seen.add(k);
        frontier.push([nxt, path]);
      }
    }
    return null;
  }

  function passes(value, op, limit) {
    if (op === ">=") return value >= limit;
    if (op === "<") return value < limit;
    if (op === "between") return value >= limit[0] && value <= limit[1];
    throw new Error(op);
  }

  function factsFrom(patient, kb) {
    const ids = new Set(kb.inputs.map(i => i.id));
    const facts = new Set((patient.symptoms || []).filter(s => ids.has(s)));
    kb.thresholds.forEach(t => {
      const v = patient[t.number];
      if (v !== undefined && v !== null && v !== "" && !isNaN(v) && passes(Number(v), t.op, t.value)) facts.add(t.fact);
    });
    kb.choices.forEach(ch => {
      const picked = patient[ch.id] || ch.options[0].value;
      ch.options.forEach(o => { if (o.value === picked && o.fact) facts.add(o.fact); });
    });
    return facts;
  }

  function create(kb) {
    const clauses = toHorn(kb);
    const decisions = {};
    kb.decisions.forEach(d => (decisions[d.id] = d));

    function choose(known) {
      const fired = kb.decisions.filter(d => known.has(d.id));
      if (!fired.length) return [decisions.none];
      const order = kb.level_order;
      const top = Math.min(...fired.map(d => order.indexOf(d.level)));
      if (order[top] === "refer") return fired.filter(d => d.level === "refer");
      return fired.slice().sort((a, b) => order.indexOf(a.level) - order.indexOf(b.level));
    }

    function assess(patient) {
      const facts = factsFrom(patient, kb);
      const { known, trace } = forwardChain(clauses, facts);
      const chosen = choose(known);
      const primary = chosen[0];
      const proof = primary.id !== "none" ? backwardChain(clauses, facts, primary.id) : null;
      const goals = Array.from(new Set(chosen.flatMap(d => d.goals)));
      const init = new Set(["at_clinic"]);
      if (facts.has("rdt_positive") || facts.has("rdt_negative")) init.add("rdt_done");
      const steps = plan(kb.actions, init, goals) || [];
      const likelihood = {};
      Object.entries(kb.likelihood).forEach(([disease, ladder]) => {
        likelihood[disease] = Math.max(0, ...ladder.filter(([a]) => known.has(a)).map(([, l]) => l));
      });
      const whyNot = {};
      [["lassa_fever", "suspected_lassa"], ["malaria", "malaria_confirmed"], ["typhoid", "suspected_typhoid"]].forEach(([d, atom]) => {
        if (!known.has(atom)) whyNot[d] = missingFor(clauses, known, atom);
      });
      return {
        facts: Array.from(facts).sort(),
        known: Array.from(known).sort(),
        trace: trace.map(c => [c.rule, c.premises, c.conclusion]),
        decision: primary.id,
        level: primary.level,
        also: chosen.slice(1).map(d => d.id),
        likelihood,
        proof,
        why: proof ? leaves(proof) : [],
        rules_used: proof ? rulesUsed(proof) : [],
        plan: steps.map(a => a.name),
        plan_text: steps.map(a => a.text),
        why_not: whyNot
      };
    }

    return { kb, clauses, decisions, assess };
  }

  const api = { create, toHorn, forwardChain, backwardChain, plan, factsFrom };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FeverCheckEngine = api;
})(this);
