"""Minimal QR Code Model 2 encoder for WiFi stream connection URLs.

The QR Code generation algorithm and tables are derived from the MIT-licensed
"QR Code generator library" by Project Nayuki:
https://www.nayuki.io/page/qr-code-generator-library

Copyright (c) Project Nayuki. (MIT License)

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:
- The above copyright notice and this permission notice shall be included in
  all copies or substantial portions of the Software.
- The Software is provided "as is", without warranty of any kind, express or
  implied, including but not limited to the warranties of merchantability,
  fitness for a particular purpose and noninfringement. In no event shall the
  authors or copyright holders be liable for any claim, damages or other
  liability, whether in an action of contract, tort or otherwise, arising from,
  out of or in connection with the Software or the use or other dealings in the
  Software.
"""

from __future__ import annotations

from collections import deque
from itertools import cycle

# Error correction level M tables: index 0 is a padding cell, 1..40 are versions.
_ECC_CODEWORDS_PER_BLOCK_M = (
    -1,
    10,
    16,
    26,
    18,
    24,
    16,
    18,
    22,
    22,
    26,
    30,
    22,
    22,
    24,
    24,
    28,
    28,
    26,
    26,
    26,
    26,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
)
_NUM_ERROR_CORRECTION_BLOCKS_M = (
    -1,
    1,
    1,
    1,
    2,
    2,
    4,
    4,
    4,
    5,
    5,
    5,
    8,
    9,
    9,
    10,
    10,
    11,
    13,
    14,
    16,
    17,
    17,
    18,
    20,
    21,
    23,
    25,
    26,
    28,
    29,
    31,
    33,
    35,
    37,
    38,
    40,
    43,
    45,
    47,
    49,
)
_MASK_PATTERNS = (
    lambda x, y: (x + y) % 2,
    lambda x, y: y % 2,
    lambda x, y: x % 3,
    lambda x, y: (x + y) % 3,
    lambda x, y: (x // 3 + y // 2) % 2,
    lambda x, y: x * y % 2 + x * y % 3,
    lambda x, y: (x * y % 2 + x * y % 3) % 2,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2,
)
_PENALTY_N1 = 3
_PENALTY_N2 = 3
_PENALTY_N3 = 40
_PENALTY_N4 = 10


class DataTooLongError(ValueError):
    """The text does not fit in any QR Code version."""


class _BitBuffer(list):
    def append_bits(self, value: int, length: int) -> None:
        if length < 0 or value >> length:
            raise ValueError("Value out of range")
        self.extend((value >> index) & 1 for index in reversed(range(length)))


class QRCode:
    """A square QR Code matrix where True modules are dark."""

    def __init__(self, version: int, datacodewords: bytearray, mask: int = -1):
        if not 1 <= version <= 40:
            raise ValueError("Version value out of range")
        if not -1 <= mask <= 7:
            raise ValueError("Mask value out of range")
        self.version = version
        self.size = version * 4 + 17
        self.modules = [[False] * self.size for _ in range(self.size)]
        self._isfunction = [[False] * self.size for _ in range(self.size)]
        self._draw_function_patterns()
        self._draw_codewords(self._add_ecc_and_interleave(datacodewords))
        if mask == -1:
            best_penalty = 1 << 32
            for candidate in range(8):
                self._apply_mask(candidate)
                self._draw_format_bits(candidate)
                penalty = self._get_penalty_score()
                if penalty < best_penalty:
                    mask = candidate
                    best_penalty = penalty
                self._apply_mask(candidate)
        self.mask = mask
        self._apply_mask(mask)
        self._draw_format_bits(mask)
        del self._isfunction

    def matrix(self) -> list[list[bool]]:
        return [row[:] for row in self.modules]

    def _draw_function_patterns(self) -> None:
        for index in range(self.size):
            self._set_function_module(6, index, index % 2 == 0)
            self._set_function_module(index, 6, index % 2 == 0)
        self._draw_finder_pattern(3, 3)
        self._draw_finder_pattern(self.size - 4, 3)
        self._draw_finder_pattern(3, self.size - 4)
        positions = self._alignment_pattern_positions()
        count = len(positions)
        for row in range(count):
            for column in range(count):
                if (row, column) not in ((0, 0), (0, count - 1), (count - 1, 0)):
                    self._draw_alignment_pattern(positions[row], positions[column])
        self._draw_format_bits(0)
        self._draw_version()

    def _draw_format_bits(self, mask: int) -> None:
        # Error correction level M has format bits 00.
        data = mask
        remainder = data
        for _ in range(10):
            remainder = (remainder << 1) ^ ((remainder >> 9) * 0x537)
        bits = (data << 10 | remainder) ^ 0x5412
        for index in range(6):
            self._set_function_module(8, index, _bit(bits, index))
        self._set_function_module(8, 7, _bit(bits, 6))
        self._set_function_module(8, 8, _bit(bits, 7))
        self._set_function_module(7, 8, _bit(bits, 8))
        for index in range(9, 15):
            self._set_function_module(14 - index, 8, _bit(bits, index))
        for index in range(8):
            self._set_function_module(self.size - 1 - index, 8, _bit(bits, index))
        for index in range(8, 15):
            self._set_function_module(8, self.size - 15 + index, _bit(bits, index))
        self._set_function_module(8, self.size - 8, True)

    def _draw_version(self) -> None:
        if self.version < 7:
            return
        remainder = self.version
        for _ in range(12):
            remainder = (remainder << 1) ^ ((remainder >> 11) * 0x1F25)
        bits = self.version << 12 | remainder
        for index in range(18):
            bit = _bit(bits, index)
            a = self.size - 11 + index % 3
            b = index // 3
            self._set_function_module(a, b, bit)
            self._set_function_module(b, a, bit)

    def _draw_finder_pattern(self, x: int, y: int) -> None:
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                xx, yy = x + dx, y + dy
                if 0 <= xx < self.size and 0 <= yy < self.size:
                    self._set_function_module(xx, yy, max(abs(dx), abs(dy)) not in (2, 4))

    def _draw_alignment_pattern(self, x: int, y: int) -> None:
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                self._set_function_module(
                    x + dx, y + dy, max(abs(dx), abs(dy)) != 1
                )

    def _set_function_module(self, x: int, y: int, dark: bool) -> None:
        self.modules[y][x] = dark
        self._isfunction[y][x] = True

    def _add_ecc_and_interleave(self, data: bytearray) -> bytearray:
        version = self.version
        if len(data) != self._num_data_codewords(version):
            raise ValueError("Invalid data codeword count")
        numblocks = _NUM_ERROR_CORRECTION_BLOCKS_M[version]
        blockecclen = _ECC_CODEWORDS_PER_BLOCK_M[version]
        rawcodewords = self._num_raw_data_modules(version) // 8
        numshortblocks = numblocks - rawcodewords % numblocks
        shortblocklen = rawcodewords // numblocks
        blocks = []
        divisor = self._reed_solomon_divisor(blockecclen)
        offset = 0
        for index in range(numblocks):
            length = shortblocklen - blockecclen + (0 if index < numshortblocks else 1)
            dat = bytearray(data[offset : offset + length])
            offset += len(dat)
            ecc = self._reed_solomon_remainder(dat, divisor)
            if index < numshortblocks:
                dat.append(0)
            blocks.append(dat + ecc)
        result = bytearray()
        for index in range(len(blocks[0])):
            for column, block in enumerate(blocks):
                if index != shortblocklen - blockecclen or column >= numshortblocks:
                    result.append(block[index])
        return result

    def _draw_codewords(self, data: bytearray) -> None:
        bit_index = 0
        for right in range(self.size - 1, 0, -2):
            if right <= 6:
                right -= 1
            for vertical in range(self.size):
                for column in range(2):
                    x = right - column
                    upward = (right + 1) & 2 == 0
                    y = self.size - 1 - vertical if upward else vertical
                    if not self._isfunction[y][x] and bit_index < len(data) * 8:
                        self.modules[y][x] = _bit(
                            data[bit_index >> 3], 7 - (bit_index & 7)
                        )
                        bit_index += 1
        if bit_index != len(data) * 8:
            raise RuntimeError("QR Code bit placement mismatch")

    def _apply_mask(self, mask: int) -> None:
        masker = _MASK_PATTERNS[mask]
        for y in range(self.size):
            for x in range(self.size):
                if masker(x, y) == 0 and not self._isfunction[y][x]:
                    self.modules[y][x] = not self.modules[y][x]

    def _get_penalty_score(self) -> int:
        result = 0
        size = self.size
        modules = self.modules
        for y in range(size):
            runcolor = False
            runlength = 0
            history = deque([0] * 7, 7)
            for x in range(size):
                if modules[y][x] == runcolor:
                    runlength += 1
                    if runlength == 5:
                        result += _PENALTY_N1
                    elif runlength > 5:
                        result += 1
                else:
                    self._finder_penalty_add_history(runlength, history)
                    if not runcolor:
                        result += self._finder_penalty_count(history) * _PENALTY_N3
                    runcolor = modules[y][x]
                    runlength = 1
            result += self._finder_penalty_terminate(runcolor, runlength, history) * _PENALTY_N3
        for x in range(size):
            runcolor = False
            runlength = 0
            history = deque([0] * 7, 7)
            for y in range(size):
                if modules[y][x] == runcolor:
                    runlength += 1
                    if runlength == 5:
                        result += _PENALTY_N1
                    elif runlength > 5:
                        result += 1
                else:
                    self._finder_penalty_add_history(runlength, history)
                    if not runcolor:
                        result += self._finder_penalty_count(history) * _PENALTY_N3
                    runcolor = modules[y][x]
                    runlength = 1
            result += self._finder_penalty_terminate(runcolor, runlength, history) * _PENALTY_N3
        for y in range(size - 1):
            for x in range(size - 1):
                if (
                    modules[y][x]
                    == modules[y][x + 1]
                    == modules[y + 1][x]
                    == modules[y + 1][x + 1]
                ):
                    result += _PENALTY_N2
        dark = sum(1 for row in modules for cell in row if cell)
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        return result + k * _PENALTY_N4

    def _finder_penalty_count(self, history: deque) -> int:
        n = history[1]
        core = (
            n > 0
            and history[2] == history[4] == history[5] == n
            and history[3] == n * 3
        )
        return (1 if core and history[0] >= n * 4 and history[6] >= n else 0) + (
            1 if core and history[6] >= n * 4 and history[0] >= n else 0
        )

    def _finder_penalty_terminate(
        self, current_color: bool, current_length: int, history: deque
    ) -> int:
        if current_color:
            self._finder_penalty_add_history(current_length, history)
            current_length = 0
        current_length += self.size
        self._finder_penalty_add_history(current_length, history)
        return self._finder_penalty_count(history)

    def _finder_penalty_add_history(self, current_length: int, history: deque) -> None:
        if history[0] == 0:
            current_length += self.size
        history.appendleft(current_length)

    def _alignment_pattern_positions(self) -> list[int]:
        version = self.version
        if version == 1:
            return []
        count = version // 7 + 2
        step = (
            26
            if version == 32
            else (version * 4 + count * 2 + 1) // (count * 2 - 2) * 2
        )
        positions = [self.size - 7 - index * step for index in range(count - 1)] + [6]
        return list(reversed(positions))

    @staticmethod
    def _num_raw_data_modules(version: int) -> int:
        result = (16 * version + 128) * version + 64
        if version >= 2:
            count = version // 7 + 2
            result -= (25 * count - 10) * count - 55
            if version >= 7:
                result -= 36
        return result

    @classmethod
    def _num_data_codewords(cls, version: int) -> int:
        return (
            cls._num_raw_data_modules(version) // 8
            - _ECC_CODEWORDS_PER_BLOCK_M[version]
            * _NUM_ERROR_CORRECTION_BLOCKS_M[version]
        )

    @staticmethod
    def _reed_solomon_divisor(degree: int) -> bytearray:
        result = bytearray([0] * (degree - 1) + [1])
        root = 1
        for _ in range(degree):
            for index in range(degree):
                result[index] = _reed_solomon_multiply(result[index], root)
                if index + 1 < degree:
                    result[index] ^= result[index + 1]
            root = _reed_solomon_multiply(root, 0x02)
        return result

    @staticmethod
    def _reed_solomon_remainder(data: bytearray, divisor: bytearray) -> bytearray:
        result = bytearray([0] * len(divisor))
        for byte in data:
            factor = byte ^ result.pop(0)
            result.append(0)
            for index, coefficient in enumerate(divisor):
                result[index] ^= _reed_solomon_multiply(coefficient, factor)
        return result


def _reed_solomon_multiply(x: int, y: int) -> int:
    z = 0
    for index in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> index) & 1) * x
    return z


def _bit(value: int, index: int) -> bool:
    return (value >> index) & 1 != 0


def encode_bytes(data: bytes, *, mask: int = -1) -> QRCode:
    """Encode bytes in QR byte mode at error correction level M."""
    payload = bytes(data)
    for version in range(1, 41):
        count_bits = 8 if version <= 9 else 16
        capacity = QRCode._num_data_codewords(version) * 8
        needed = 4 + count_bits + len(payload) * 8
        if len(payload) < (1 << count_bits) and needed <= capacity:
            break
    else:
        raise DataTooLongError("QR Code data is too long")
    bits = _BitBuffer()
    bits.append_bits(0x4, 4)
    bits.append_bits(len(payload), count_bits)
    for byte in payload:
        bits.append_bits(byte, 8)
    bits.append_bits(0, min(4, capacity - len(bits)))
    bits.append_bits(0, -len(bits) % 8)
    for pad in cycle((0xEC, 0x11)):
        if len(bits) >= capacity:
            break
        bits.append_bits(pad, 8)
    codewords = bytearray(len(bits) // 8)
    for index, bit in enumerate(bits):
        codewords[index >> 3] |= bit << (7 - (index & 7))
    return QRCode(version, codewords, mask)


def encode(text: str, *, mask: int = -1) -> QRCode:
    """Encode Unicode text as UTF-8 bytes into a QR Code."""
    return encode_bytes(text.encode("utf-8"), mask=mask)
