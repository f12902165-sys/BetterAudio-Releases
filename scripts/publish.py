#!/usr/bin/env python3
"""Publish staged BetterAudio installers and rebuild the public release catalog."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = {
    'BETTERTUNE': ('Pitch correction', '#F5CD45'),
    'BETTEREQ': ('Parametric equalizer', '#EC629E'),
    'BETTERSTUTTER': ('Rhythmic manipulation', '#FF9A42'),
    'BETTERESS': ('De-esser', '#43D8EE'),
    'BETTERCOMP': ('Compressor', '#9254FF'),
    'BETTERVOX': ('Vocal processing', None),
    'BETTERSTOP': ('Tape stop', None),
    'BETTERAUDIO-HUB': ('Plugin manager', None),
    'BETTERDELAY': ('Stereo delay', '#549BFF'),
    'BETTERSPACE': ('Reverb', '#8FA8FF'),
    'BETTERLIMIT': ('Mastering limiter', '#D0D7E2'),
    'BETTERDOUBLER': ('Stereo doubler', '#EF83CC'),
    'BETTERSATUR': ('Harmonic saturation', '#E7A252'),
    'BETTERKEY': ('Key detection', '#56D5A2'),
}
EXTENSIONS = {'windows': {'.exe'}, 'macos': {'.pkg', '.dmg'}}
VERSION = re.compile(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z', re.ASCII)
TAG = re.compile(r'([A-Z-]+)-v(\d+\.\d+\.\d+)-(windows|macos)\Z', re.ASCII)
SAFE_FILENAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*\Z', re.ASCII)

def version_key(value):
    if not VERSION.fullmatch(value):
        raise ValueError(f'Invalid version {value!r}; use X.Y.Z')
    return tuple(map(int, value.split('.')))

def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def staged(root):
    jobs = []
    for product_dir in sorted((root / 'installers').iterdir()):
        if not product_dir.is_dir():
            continue
        product = product_dir.name
        if product not in PRODUCTS:
            raise ValueError(f'Unknown product: {product}')
        for version_dir in sorted(product_dir.iterdir()):
            if not version_dir.is_dir():
                continue
            version = version_dir.name
            version_key(version)
            meta = version_dir / 'release.json'
            settings = json.loads(meta.read_text(encoding='utf-8-sig')) if meta.exists() else {}
            channel = settings.get('channel', 'first-access')
            if channel not in ('first-access', 'stable'):
                raise ValueError(f'{meta}: channel must be first-access or stable')
            notes_file = version_dir / 'NOTES.md'
            notes = notes_file.read_text(encoding='utf-8-sig').strip() if notes_file.exists() else f'{product} {version} — {channel}.'
            for platform_dir in sorted(version_dir.iterdir()):
                if not platform_dir.is_dir():
                    continue
                platform = platform_dir.name
                if platform not in EXTENSIONS:
                    raise ValueError(f'Unknown platform: {platform_dir}')
                files = [p for p in platform_dir.iterdir() if p.is_file() and not p.name.startswith('.') and p.name.lower() not in ('readme.md', 'readme.txt')]
                if not files:
                    continue
                if len(files) != 1 or files[0].suffix.lower() not in EXTENSIONS[platform]:
                    raise ValueError(f'{platform_dir}: expected exactly one installer ({EXTENSIONS[platform]})')
                path = files[0]
                if not SAFE_FILENAME.fullmatch(path.name):
                    raise ValueError(f'{path}: use letters, numbers, hyphens, underscores and dots only')
                if path.stat().st_size == 0:
                    raise ValueError(f'{path}: empty installer')
                if path.stat().st_size > 100 * 1024**2:
                    raise ValueError(f'{path}: exceeds GitHub git file limit; upload directly as a Release asset instead')
                jobs.append(dict(product=product, version=version, platform=platform, path=path, channel=channel, notes=notes, tag=f'{product}-v{version}-{platform}', digest=sha256(path)))
    return jobs

class GitHub:
    def __init__(self, repo):
        self.repo = repo
    def gh(self, *args):
        return subprocess.check_output(['gh', *map(str,args)], text=True)
    def releases(self):
        pages = json.loads(self.gh('api', '--paginate', '--slurp', f'repos/{self.repo}/releases?per_page=100'))
        return [r for page in pages for r in page]
    def digest(self, release, asset):
        digest = asset.get('digest') or ''
        if re.fullmatch(r'sha256:[a-f0-9]{64}', digest):
            return digest[7:]
        # Older assets may not expose a digest; hash the actual downloaded file.
        with tempfile.TemporaryDirectory() as d:
            self.gh('release', 'download', release['tag_name'], '--repo', self.repo, '--pattern', asset['name'], '--dir', d)
            return sha256(Path(d) / asset['name'])
    def create(self, job, target):
        args = ['release','create',job['tag'],str(job['path']),'--repo',self.repo,'--target',target,'--draft','--title',f"{job['product']} {job['version']} ({job['platform']})",'--notes',job['notes']]
        if job['channel'] == 'first-access':
            args.append('--prerelease')
        self.gh(*args)
        self.gh('release','edit',job['tag'],'--repo',self.repo,'--draft=false','--latest=false')

def asset_for(release, platform):
    assets = [a for a in release['assets'] if Path(a['name']).suffix.lower() in EXTENSIONS[platform]]
    if len(assets) != 1:
        raise ValueError(f"{release['tag_name']}: expected exactly one installer asset for {platform}")
    asset = assets[0]
    if not SAFE_FILENAME.fullmatch(asset['name']) or asset['size'] <= 0 or asset.get('state') != 'uploaded':
        raise ValueError(f"{release['tag_name']}: invalid asset")
    return asset

def publish(api, jobs, target):
    existing = {r['tag_name']:r for r in api.releases()}
    # Validate all existing releases before creating any new ones.
    for job in jobs:
        release = existing.get(job['tag'])
        if not release:
            continue
        if release['draft']:
            raise ValueError(f"{job['tag']}: unfinished draft exists; inspect/delete it on GitHub before retrying")
        asset = asset_for(release, job['platform'])
        if api.digest(release, asset) != job['digest'] or release['prerelease'] != (job['channel'] == 'first-access'):
            raise ValueError(f"{job['tag']}: version already published with different content/channel; increment version")
    for job in jobs:
        if job['tag'] not in existing:
            print('Publishing', job['tag'], flush=True)
            api.create(job, target)
        else:
            print('Already published:', job['tag'], flush=True)

def catalog(api):
    products = {p: {'id':p, 'name': 'BetterAudio Hub' if p == 'BETTERAUDIO-HUB' else p, 'description':v[0], 'accent':v[1], 'platforms':{}} for p,v in PRODUCTS.items()}
    for release in api.releases():
        if release['draft']:
            continue
        match = TAG.fullmatch(release['tag_name'])
        if not match:
            continue
        product, version, platform = match.groups()
        if product not in PRODUCTS:
            continue
        version_key(version)
        asset = asset_for(release, platform)
        channel = 'first-access' if release['prerelease'] else 'stable'
        channels = products[product]['platforms'].setdefault(platform,{})
        current = channels.get(channel)
        if current and version_key(current['version']) >= version_key(version):
            continue
        channels[channel] = {
            'version':version, 'tag':release['tag_name'], 'fileName':asset['name'],
            'downloadUrl':asset['browser_download_url'], 'sha256':api.digest(release,asset),
            'sizeBytes':asset['size'], 'publishedAt':release['published_at'],
            'releaseNotes':release.get('body') or '', 'releaseUrl':release['html_url'],
        }
    return {'schemaVersion':1, 'repository':api.repo, 'products':list(products.values())}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='Validate local staging only; no network')
    parser.add_argument('--catalog-only',action='store_true',help='Rebuild catalog from existing releases only')
    args = parser.parse_args()
    if args.check:
        jobs = staged(ROOT)
        for j in jobs:
            print(j['tag'], j['path'].name, j['digest'])
        print(f'{len(jobs)} installer(s) ready.')
        return
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        parser.error('GITHUB_REPOSITORY must be set to OWNER/REPO')
    api = GitHub(repo)
    if not args.catalog_only:
        target = os.environ.get('GITHUB_SHA') or subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
        publish(api, staged(ROOT), target)
    data = catalog(api)
    (ROOT/'catalog.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Catalog generated.')

if __name__ == '__main__':
    main()
