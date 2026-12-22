#!/usr/bin/env python3
"""ship                              list the tools
ship <tool> '<arguments as JSON>'   use one"""
import json
import sys
import urllib.request

data = None
if len(sys.argv) > 1:
    try:
        arguments = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    except ValueError:
        sys.exit("The arguments were not valid JSON.")
    data = json.dumps(dict(tool=sys.argv[1], arguments=arguments)).encode()
print(urllib.request.urlopen(urllib.request.Request("http://ship:8000/", data=data)).read().decode())
