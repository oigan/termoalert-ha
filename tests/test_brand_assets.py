"""Local integration branding is served directly by modern Home Assistant."""
from pathlib import Path
import struct
import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.parametrize(('filename', 'size'), [('icon.png', 256), ('icon@2x.png', 512)])
def test_local_brand_icon_is_the_existing_approved_asset(filename, size):
    published = ROOT / 'custom_components' / 'termoalert' / 'brand' / filename
    original = ROOT / 'assets' / filename
    assert published.is_file(), f'Missing HA-local brand image: {published}'
    data = published.read_bytes()
    assert data == original.read_bytes(), 'Reuse the existing icon; do not silently redesign it'
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    assert struct.unpack('>II', data[16:24]) == (size, size)
