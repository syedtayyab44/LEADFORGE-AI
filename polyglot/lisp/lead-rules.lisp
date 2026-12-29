(defpackage :leadforge-rules (:use :cl) (:export :evidence-score :verified-contact))
(in-package :leadforge-rules)

(defun evidence-score (website email syntax mx phone source contact-page)
  (min 100 (+ (if website 35 0)
              (if (and email syntax mx) 30 0)
              (if phone 15 0)
              (if source 10 0)
              (if contact-page 10 0))))

(defun verified-contact (website email syntax mx)
  (and website email syntax mx))

(assert (= 100 (evidence-score t t t t t t t)))
(assert (not (verified-contact t nil t t)))
