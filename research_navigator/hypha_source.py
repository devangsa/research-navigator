"""Read-only live consortium snapshot, kept separate from the verified local KB."""
import argparse
import json
import os
import re
import ssl
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
import truststore

DEFAULT_BASE = 'https://hypha.aicell.io/ws-user-anonymouz-tarry-pencil-69618320'

class HyphaSource:
    def __init__(self, base=None, transport=None):
        self.base = (base or os.getenv('NAVIGATOR_SOURCE_BASE') or DEFAULT_BASE).rstrip('/')
        parsed = urlsplit(self.base)
        if parsed.scheme != 'https' or parsed.hostname != 'hypha.aicell.io' or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Source must be a public HTTPS Hypha workspace base')
        self.transport = transport or self._get

    @classmethod
    def current(cls):
        """Follow the explicit workspace advertised by the supplied POC page."""
        page = 'https://hypha.aicell.io/ws-user-anonymouz-nice-deltadromeus-94456958/apps/research-navigator/'
        try:
            with urlopen(page, context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=20) as response:
                html = response.read(1_000_001)
            if len(html) <= 1_000_000:
                match = re.search(r'''const\s+BASE\s*=\s*["'](https://hypha\.aicell\.io/ws-[A-Za-z0-9_-]+)["']''', html.decode('utf-8'))
                if match:
                    return cls(match.group(1))
        except (OSError, UnicodeError, ValueError):
            pass
        return cls()

    @staticmethod
    def _get(url):
        with urlopen(url, context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=30) as response:
            return json.load(response)

    def call(self, service, tool, **arguments):
        allowed = {'eric-hub': {'sample_types', 'find_by_sample', 'find_technology', 'funding', 'proposals'},
            **{name: {'proposals'} for name in ('node-sweden', 'node-france', 'node-czech-republic')}}
        if tool not in allowed.get(service, set()):
            raise ValueError('Not an allowed read-only source tool')
        url = f'{self.base}/services/{service}/{tool}'
        if arguments:
            url += '?' + urlencode(arguments)
        value = self.transport(url)
        # Hypha wraps JSON in a JSON string; accept either representation.
        for _ in range(2):
            if not isinstance(value, str):
                break
            value = json.loads(value)
        return value

    def discover(self, sample_type, live=True, applicant='sme', include_proposals=False):
        vocabulary = self.call('eric-hub', 'sample_types')
        if not isinstance(vocabulary, list):
            raise ValueError('Unexpected sample_types response')
        entry = next((row for row in vocabulary if row.get('term') == sample_type), None)
        if entry is None:
            raise ValueError('Select an exact term from sample_types; map free words using its definition first')
        offers = self.call('eric-hub', 'find_by_sample', sample_type=sample_type, live=str(live).lower())
        snapshot = {'source_base': self.base, 'sample_word': entry, 'technique_and_where': offers,
            'who_pays_raw': self.call('eric-hub', 'funding', open_to=applicant),
            'verification_notice': 'Source snapshot only. Waiting hub words and Node values cannot establish a verified match. Funding labels are not a current eligibility decision.'}
        if include_proposals:
            services = {'eric-hub'} | {node['service'] for result in offers.get('results', []) for node in result.get('nodes', [])}
            snapshot['owner_evidence_and_proposals'] = {service: self.call(service, 'proposals') for service in sorted(services)}
        return snapshot

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    parser.add_argument('--sample-type', default='Thick or 3D sample')
    parser.add_argument('--include-proposals', action='store_true')
    args = parser.parse_args()
    print(json.dumps(HyphaSource(args.base).discover(args.sample_type, include_proposals=args.include_proposals), indent=2, ensure_ascii=True))

if __name__ == '__main__':
    main()
