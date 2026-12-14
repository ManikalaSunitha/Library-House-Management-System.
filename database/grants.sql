-- Run as your database administrator after creating library_app@127.0.0.1.
GRANT SELECT, INSERT, UPDATE ON online_library.members TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT ON online_library.book_copies TO 'library_app'@'127.0.0.1';
GRANT SELECT ON online_library.book_loans TO 'library_app'@'127.0.0.1';
GRANT SELECT ON online_library.v_library_loans TO 'library_app'@'127.0.0.1';
GRANT EXECUTE ON PROCEDURE online_library.change_library_loan TO 'library_app'@'127.0.0.1';
GRANT SELECT ON online_library.admission_roster TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT ON online_library.member_admissions TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE ON online_library.registration_requests TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE ON online_library.portal_accounts TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT, DELETE ON online_library.portal_sessions TO 'library_app'@'127.0.0.1';
GRANT SELECT, INSERT ON online_library.portal_events TO 'library_app'@'127.0.0.1';
GRANT SELECT ON online_library.sample_inventory TO 'library_app'@'127.0.0.1';

