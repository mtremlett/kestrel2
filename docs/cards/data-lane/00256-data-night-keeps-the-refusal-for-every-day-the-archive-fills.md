- [x] **URGENT Every day the night takes from the archive, after the broker was asked for it, keeps the broker's words**
  Root-blocker row RB-1181. Its second step: every fallback keeps the broker's reason.
  Must be true: when the night asked the broker for a line and was answered, each day inside the span it asked for that ends up held from the archive has the broker's words kept beside it, its refusal or that no bar of its stood, not only the last session. A day older than the span asked for gets no words, since the broker was never asked for it. A broker that was not asked or not heard gives no words for those earlier days. What is kept for the last session stays as it is.
  Seen failing: on main at acc997618 the named test finds the store audit naming days from the free source with no refusal of the broker, though the night asked the broker for them and was answered.
  Done when: the named test passes: one line the broker refuses and one it gives less a day of, both filled from the archive, and the store audit names no day of either as never refused.
  The night's own module for asking the broker is the only file to change, with no change to what other modules call. The failure patterns page names that file already, and the builder writes nothing there. The churn guard's other half holds a further mend of a file mended this often to leaving it no longer than it was found: the builder folds or cuts inside that module as it adds, changing no behaviour but the one this card names. The tick goes in this same change, with a short entry in the lane's notes.
  {id: data-night-keeps-the-refusal-for-every-day-the-archive-fills; outcome: fl; goal: FL; files: lab/universe_broker.py, tests/unit/test_lab_universe_broker_every_day.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_broker_every_day.py::test_every_day_the_archive_fills_after_the_broker_was_heard_passes_the_store_audit;
      row: RB-1181;
      priority: urgent;
      risk: code;
      size: S;
      model: opus}
