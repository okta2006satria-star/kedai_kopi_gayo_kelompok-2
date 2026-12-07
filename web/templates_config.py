"""
Konfigurasi terpusat Jinja2Templates.

Jinja2 3.1.x memiliki bug di LRUCache yang menyebabkan
  TypeError: cannot use 'tuple' as a dict key (unhashable type: 'dict')
pada Python 3.14+. Workaround resmi (issue #2180) adalah
menonaktifkan cache dengan env.cache = None.
"""
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="web/templates")
# Disable cache — fix untuk Python 3.14 (Jinja2 issue #2180)
templates.env.cache = None  # type: ignore[assignment]
