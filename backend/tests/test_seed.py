import zlib

from app.seed import _server_seed


def test_server_seed_is_valid_postgresql_integer_for_high_bit_crc32():
    hostname = "mum-dc1-db-02"
    crc32 = zlib.crc32(hostname.encode())

    assert crc32 > 0x7FFFFFFF
    assert _server_seed(hostname) == crc32 & 0x7FFFFFFF
    assert 0 <= _server_seed(hostname) <= 0x7FFFFFFF
