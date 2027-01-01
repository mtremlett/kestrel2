- [ ] **URGENT The store audit tells each fault once and says which databases hold its line**
  Root-blocker row RB-854. A five-minute line is listed in both price databases, and the audit goes through the two lists one after the other, so each such line is counted twice with its bars and its faults. On 1 January 2027 it told 965 hundredfold bars as 1,930.
  Must be true: a line and span listed in both databases is one line of the audit: its bars and faults are counted once. The audit's words then say how many faults stand on lines held in which databases, by the files' names, in the form "market_live.db and market_history.db N" for a line in both and "market_history.db N" for a line in the long one alone. Every fault told today is still told: the same fault on two lines is two, a line held in one database alone is judged as now, and no check is changed.
  Seen failing: on main at 14cd37d01 the named test runs the audit's own command over three wrong five-minute bars on two lines, and it tells six.
  For the builder: the audit reads a five-minute line from the short database whichever list named it, so the second count is the same answer twice. The answers it keeps between runs stay in their form. Title the change feat(data): this module has been mended often.
  Done when: the named test finds three faults told as three, the two faults of a daily line told beside them, the databases named, and a second run saying the same.
  {id: data-audit-tells-a-fault-once-and-names-its-databases; outcome: fl; goal: FL; files: desk/audit.py, tests/unit/test_audit_told_once.py; evidence: records-2026-12-30; check: tests/unit/test_audit_told_once.py::test_a_fault_of_a_line_held_in_both_databases_is_told_once_with_the_databases_named;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
