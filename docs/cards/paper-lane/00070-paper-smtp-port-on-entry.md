- [x] An SMTP_PORT that is not a number is refused when the email door is made, so the pre-flight's email probe never says
      {id: paper-smtp-port-on-entry; files: desk/messenger_parts.py, tests/unit/test_messenger_parts.py; check: tests/unit/test_messenger_parts.py::test_a_port_that_is_no_number_is_refused_when_the_door_is_made}
