"""Expand roast fields without interpreting their values as paths."""

import re
from pathlib import Path


def expand_autosave_path(template:str, fields:list[tuple[str,str]]) -> str:
    values = dict(fields)
    # Older Autosave Help tables also use these spellings.
    for alias, field in [('currdatetime', 'currtime'), ('co2pergreenkg', 'co2batchpergreenkg')]:
        if field in values:
            values.setdefault(alias, values[field])
    # Match the longest field first, e.g. ~date_long before ~date.
    names = '|'.join(re.escape(name) for name in sorted(values, key=len, reverse=True))
    token = re.compile(f'~({names})', re.IGNORECASE | re.ASCII)

    def replace(match:re.Match[str]) -> str:
        return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', values[match[1].lower()])

    parts = []
    for part in Path(template).parts:
        # Preserve literal directory names and expand each field exactly once.
        name, count = token.subn(replace, part)
        if count:
            name = name.rstrip(' .') or '_'
            if re.fullmatch(r'CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]',
                            name.partition('.')[0].rstrip(), re.IGNORECASE):
                name = '_' + name
        parts.append(name)
    return str(Path(*parts))
