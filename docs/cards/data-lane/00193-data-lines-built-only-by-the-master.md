- [x] **Every line the desk's data modules judge comes from the instrument master, never built by hand** (UNI-02 UNI-06)
      {id: data-lines-built-only-by-the-master; files: desk/lines.py, desk/audit.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_no_data_module_of_the_desk_but_the_master_builds_a_line}
