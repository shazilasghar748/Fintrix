# FINTRIX project team: Umamah Syed (Reg. No. 231346) and Shazil Asghar (Reg. No. 231324).
#!/usr/bin/env python3
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
