import os
import pathlib
import pty
import select
import subprocess
import sys
import termios
import unittest


class SmtpPasswordTest(unittest.TestCase):
    def test_paste(self):
        for text, expected in [
            (b'test-secret\x7fx', 'test-secrex'),
            (b'old\x15\x1b[200~test-secret !@#\r\n\x1b[201~', 'test-secret !@#'),
            (b'\x1b[200~test-secret\ny\n\x1b[201~', None),
        ]:
            with self.subTest(text=text):
                self.check_prompt(text, expected)

    def check_prompt(self, text, expected):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        before = termios.tcgetattr(slave)
        cli = pathlib.Path(__file__).with_name('skillvector')
        script = '''
import runpy, sys
read_password = runpy.run_path(sys.argv[1])['smtp_password']
try:
    password = read_password()
except ValueError:
    sys.exit(2)
sys.exit(0 if password == sys.argv[2] else 1)
'''
        with subprocess.Popen([sys.executable, '-I', '-c', script, cli, expected or ''],
                              stdin=slave, stdout=slave, stderr=slave) as child:
            try:
                def read_until(marker):
                    output = b''
                    while marker not in output:
                        self.assertTrue(select.select([master], [], [], 3)[0], output)
                        output += os.read(master, 4096)
                    self.assertNotIn(b'test-secret', output)
                    return output

                read_until(b': ')
                os.write(master, text)
                if expected is not None:
                    read_until(b'*')
                    os.write(master, b'\r')
                read_until(b'\x1b[?2004l')
                self.assertEqual(child.wait(timeout=3), 2 if expected is None else 0)
                self.assertEqual(termios.tcgetattr(slave), before)
            finally:
                child.kill()


if __name__ == '__main__':
    unittest.main()
