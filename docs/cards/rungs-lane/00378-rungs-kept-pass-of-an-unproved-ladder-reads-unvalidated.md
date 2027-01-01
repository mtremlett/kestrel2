- [ ] **URGENT The results table never shows a pass or a paper trial from a ladder that is not proved now: it says UNVALIDATED, what was answered then, and why** Root-blocker row RB-1270, its second and third clauses, on the page a person reads.
  Why: the door to a ticket asks whether the ladder that gave an answer is the one that stands now and is proved. The results table asks neither. It prints an answer as it was given and counts it, so a pass given before a rung was mended is still read as a pass.
  Must be true: a kept pass or paper trial is told as it was given only when the ladder that gave it is the one that runs now and that ladder is validated, its pass rates counted and its attacks refused. Any other opens with UNVALIDATED, then what was answered then and why it does not stand: given by another ladder, or the standing ladder's own words for what it lacks. The table's count of verdicts counts it as UNVALIDATED and never as a pass or a trial, and the list of candidates names none of them. A refusal stays a refusal, and a rule judged away from its author's market stays told as unproven, as today.
  Left alone: the kept rows, which the paper desk reads; every rung, mark and figure; who has a ticket.
  Seen failing: 1 January 2027, on main at 28b3820e0, by the results command: a pass kept from an older ladder is printed PASSED and counted as one.
  Done when: the named test keeps a pass of an older ladder, a pass and a trial of this one with its count outside a band, and a refusal, and reads the command's own lines: three UNVALIDATED, each with its reason, and one refused.
  For the builder: the title starts with feat. It follows two cards: the one that makes lab.judge_counted.standing say when a ladder is validated, and the one on old answers, which holds the same file.
  {id: rungs-kept-pass-of-an-unproved-ladder-reads-unvalidated; outcome: ag; goal: AG; files: lab/judge_results.py, tests/unit/test_lab_judge_results.py, tests/unit/test_lab_judge_results_unvalidated.py; after: rungs-pass-counts-only-from-an-attacked-ladder, rungs-answer-over-three-months-old-asked-again; evidence: his-2027-01-01; check: tests/unit/test_lab_judge_results_unvalidated.py::test_an_answer_of_another_ladder_or_one_not_proved_is_shown_as_unvalidated;
      row: RB-1270;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
