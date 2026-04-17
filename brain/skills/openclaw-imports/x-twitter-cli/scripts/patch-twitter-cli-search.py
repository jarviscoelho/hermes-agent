#!/usr/bin/env python3
from pathlib import Path
import sys

TARGET = Path('/opt/twitter-cli/lib/python3.12/site-packages/x_client_transaction/utils.py')

OLD = '''def get_ondemand_file_url(response: bs4.BeautifulSoup):
    file_url = None
    on_demand_file = ON_DEMAND_FILE_REGEX.search(str(response))
    if on_demand_file:
        filename = on_demand_file.group(1)
        file_url = ON_DEMAND_FILE_URL.format(filename=filename)
    return file_url
'''

NEW = '''def get_ondemand_file_url(response: bs4.BeautifulSoup):
    file_url = None
    response_text = str(response)
    on_demand_file = ON_DEMAND_FILE_REGEX.search(response_text)
    if on_demand_file:
        filename = on_demand_file.group(1)
        file_url = ON_DEMAND_FILE_URL.format(filename=filename)
        return file_url

    # Fallback for newer X runtime manifests where chunk names and chunk hashes
    # are emitted as two numeric maps, e.g. 20113:"ondemand.s" and later
    # 20113:"fa9fd7b". In that format the legacy regex above returns None.
    chunk_name_match = re.search(r'(\\d+):"ondemand\\.s"', response_text)
    if chunk_name_match:
        chunk_id = chunk_name_match.group(1)
        hash_matches = re.findall(rf'{re.escape(chunk_id)}:"([\\w]+)"', response_text)
        for candidate in reversed(hash_matches):
            if candidate and candidate != 'ondemand.s':
                file_url = ON_DEMAND_FILE_URL.format(filename=candidate)
                return file_url
    return file_url
'''


def main() -> int:
    if not TARGET.exists():
        print(f'missing target: {TARGET}', file=sys.stderr)
        return 1

    text = TARGET.read_text()
    if NEW in text:
        print('already_patched')
        return 0
    if OLD not in text:
        print('unexpected_target_contents', file=sys.stderr)
        return 2

    TARGET.write_text(text.replace(OLD, NEW))
    print('patched')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
