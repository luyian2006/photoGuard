"""Extract embedded review thumbnails as data, without executing report scripts."""
import argparse
import base64
from html.parser import HTMLParser
import json
from pathlib import Path
import re


def extract(source, output):
    output.mkdir(parents=True, exist_ok=True)
    html = source.read_text(encoding='utf-8-sig')
    match = re.search(r'const\s+data\s*=\s*', html)
    cases = []
    if match:
        data, _ = json.JSONDecoder().raw_decode(html[match.end():])
        for item in data:
            row = {k: v for k, v in item.items() if k != 'pics'}
            paths = []
            for index, url in enumerate(item['pics']):
                if not url.startswith('data:image/'):
                    continue
                path = output / f"{item['n']}_{index}.jpg"
                path.write_bytes(base64.b64decode(url.split(',', 1)[1]))
                paths.append(path.name)
            row['images'] = paths
            cases.append(row)
    else:
        class Parser(HTMLParser):
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'img' and attrs.get('src', '').startswith('data:image/'):
                    path = output / f'scene_{len(cases):02d}.jpg'
                    path.write_bytes(base64.b64decode(attrs['src'].split(',', 1)[1]))
                    cases.append(dict(images=[path.name], alt=attrs.get('alt', '')))
        Parser().feed(html)
    (output / 'manifest.json').write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding='utf-8')
    # Report text only; never print embedded media.
    text = re.sub(r'data:image/[^"\s>]+', '[embedded image]', html)
    text = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', '', text)
    text = re.sub('<[^>]+>', ' ', text)
    print(source.name, len(cases), 'records')
    print(re.sub(r'\s+', ' ', text)[:12000])
    if match:
        for row in cases:
            print(row['n'], row.get('title'), 'GT', row.get('gt'), 'marks', row.get('marks'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    extract(args.source, args.output)
