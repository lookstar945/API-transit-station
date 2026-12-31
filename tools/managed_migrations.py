"""Narrow exceptions for newly added official migrations, not a SQL parser."""
import re
import subprocess


# Pin the reviewed history: 136 introduced this constraint, 171 exempted
# billing_mode='video', and 172 also exempted token-billed video by count.
# No later migration in this tree replaces it. A different history needs
# review even if it still contains 172 unchanged.
# bbdd6de93857a7c3c1a678488f9a963ba4406896:backend/migrations
_TREE = '4d1eb86552c7ca97ea619d2774bfebf1404ccabd'
_PRIOR = 'backend/migrations/172_video_per_second_billing_metadata.sql'
_SIZES = b"'1K', '2K', '4K', 'mixed'"
_OLD = b"""ALTER TABLE usage_logs
    DROP CONSTRAINT IF EXISTS usage_logs_image_billing_size_check;

ALTER TABLE usage_logs
    ADD CONSTRAINT usage_logs_image_billing_size_check
    CHECK (
        image_count <= 0
        OR billing_mode = 'video'
        OR COALESCE(video_count, 0) > 0
        OR (
            image_size IS NOT NULL
            AND image_size IN ('1K', '2K', '4K', 'mixed')
        )
    ) NOT VALID;
"""
_PREFIX, _SUFFIX = _OLD.split(_SIZES)
_SIZE = rb"'(?:[1-9][0-9]{0,8}K|mixed)'"
_EXPANSION = re.compile(
    rb'(?:--[ -~]*\n)*' + re.escape(_PREFIX)
    + rb'(' + _SIZE + rb'(?:, ' + _SIZE + rb')*)' + re.escape(_SUFFIX)
)


def safe_check_expansion(path, raw, baseline, root) -> bool:
    """Approve only a wider image size list; caller verifies the file is new."""
    # The reviewed tree ends at 252. Never insert earlier or run outside
    # the migration transaction (DROP and ADD must succeed together).
    name = re.fullmatch(r'backend/migrations/([0-9]{3})_[a-z0-9_]+\.sql', path)
    if not name or int(name[1]) <= 252 or path.endswith('_notx.sql'):
        return False
    if not re.fullmatch('[0-9a-f]{40}', baseline) or not isinstance(raw, bytes):
        return False
    match = _EXPANSION.fullmatch(raw)
    if not match:
        return False
    # A strict superset of non-null literals cannot reject an old row. Keep
    # every other byte of the DDL fixed, including the exemptions and NOT VALID.
    sizes = match[1].split(b', ')
    unique = set(sizes)
    if len(unique) != len(sizes) or not set(_SIZES.split(b', ')) < unique:
        return False
    try:
        tree = subprocess.check_output(
            ['git', '--no-replace-objects', 'rev-parse', '--verify', f'{baseline}:backend/migrations'],
            cwd=root, stderr=subprocess.DEVNULL,
        )
        if tree.strip() != _TREE.encode('ascii'):
            return False
        history = subprocess.check_output(
            ['git', '--no-replace-objects', 'show', f'{baseline}:{_PRIOR}'],
            cwd=root, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return history.count(_OLD) == 1
