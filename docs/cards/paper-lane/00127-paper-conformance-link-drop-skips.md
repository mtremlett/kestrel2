- [x] **A conformance step whose link drops mid-send is that step's named SKIP, never a pass or the end of the run**
      {id: paper-conformance-link-drop-skips; files: desk/conformance.py, desk/conformance_parts.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_link_lost_inside_one_conformance_step_skips_it_by_name_and_the_rest_run}
