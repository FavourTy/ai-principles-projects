(define (domain fevercheck)
  (:requirements :strips)
  (:predicates (at_clinic) (blood_culture_sent) (dsno_notified) (isolated) (malaria_treated) (ppe_on) (prereferral_given) (rdt_done) (rechecked) (referred) (review_booked))
  (:action wear_ppe
    :precondition (and (at_clinic))
    :effect (and (ppe_on)))
  (:action isolate_patient
    :precondition (and (at_clinic) (ppe_on))
    :effect (and (isolated)))
  (:action notify_dsno
    :precondition (and (isolated))
    :effect (and (dsno_notified)))
  (:action refer_to_lassa_centre
    :precondition (and (at_clinic) (dsno_notified))
    :effect (and (referred) (not (at_clinic))))
  (:action give_prereferral_dose
    :precondition (and (at_clinic))
    :effect (and (prereferral_given)))
  (:action refer_to_hospital
    :precondition (and (at_clinic))
    :effect (and (referred) (not (at_clinic))))
  (:action do_rdt
    :precondition (and (at_clinic))
    :effect (and (rdt_done)))
  (:action check_again
    :precondition (and (at_clinic) (rdt_done))
    :effect (and (rechecked)))
  (:action send_blood_culture
    :precondition (and (at_clinic))
    :effect (and (blood_culture_sent)))
  (:action give_act
    :precondition (and (at_clinic) (rdt_done))
    :effect (and (malaria_treated)))
  (:action book_review
    :precondition (and (at_clinic))
    :effect (and (review_booked)))
)
