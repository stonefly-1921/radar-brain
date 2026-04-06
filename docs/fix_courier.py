# -*- coding: utf-8 -*-
content = open(r'E:\radar-brain\docs\gen_pdf.py', 'rb').read()
content = content.replace(b'pdf.set_font("Courier", size=9)', b'pdf.set_font("sim", size=9)')
open(r'E:\radar-brain\docs\gen_pdf.py', 'wb').write(content)
print('done')
