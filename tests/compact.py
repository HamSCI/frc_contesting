"""Decode the compact /spots answer in tests, the way static/js/spotfeed.js does in the browser."""
import json
import os
import shutil
import subprocess

SPOTFEED = os.path.join(os.path.dirname(__file__), '..', 'static', 'js', 'spotfeed.js')

# The keys, in order, of the objects the pre-lean /spots answer gave.
OLD_KEYS = ('drift', 'frequency', 'band', 'mode', 'rx_lat', 'rx_lon', 'rx_sign', 'snr',
            'power', 'dt', 'sync', 'time', 'tx_lat', 'tx_lon', 'tx_sign')
# The keys browser code reads, plus band, which the server still sends.
SENT_KEYS = ('drift', 'frequency', 'band', 'mode', 'snr', 'power', 'time', 'tx_lat', 'tx_lon', 'tx_sign')
RX_KEYS = ('rx_sign', 'rx_lat', 'rx_lon')
DROPPED_KEYS = ('dt', 'sync')


def decode(answer):
    """Python mirror of decodeSpots."""
    rx = answer.get('rx') or {}
    idx = {f: i for i, f in enumerate(answer['fields'])}
    out = []
    for row in answer['rows']:
        o = {k: (row[idx[k]] if k in idx else None) for k in OLD_KEYS}
        if 'cq_zone' in idx:                    # the table answer
            o['cq_zone'] = row[idx['cq_zone']]
        o['rx_sign'], o['rx_lat'], o['rx_lon'] = rx.get('sign'), rx.get('lat'), rx.get('lon')
        out.append(o)
    return out


def node_decode(answer):
    """Run the real browser decoder (spotfeed.js) under Node."""
    node = shutil.which('node') or '/usr/bin/node'
    script = ("const {decodeSpots}=require(process.argv[1]);let s='';"
              "process.stdin.on('data',d=>s+=d).on('end',()=>"
              "process.stdout.write(JSON.stringify(decodeSpots(JSON.parse(s)))));")
    r = subprocess.run([node, '-e', script, os.path.abspath(SPOTFEED)], input=json.dumps(answer),
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)
