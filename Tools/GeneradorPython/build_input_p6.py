import os
os.environ['P6_SOLO_INPUT'] = '1'
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_p6.py'), encoding='utf-8').read())
