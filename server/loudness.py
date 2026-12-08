"""
Loudness normalization before uploading a track to a creative tonie.

Audio dramas from different sources differ a lot in level - without this, one
episode is whisper-quiet and the next blasts out of the box. Each track is
measured with ffmpeg's EBU R128 meter (`ebur128`) and then brought to the target
loudness with a plain linear gain (`volume`), plus a peak limiter only where the
gain would push peaks above -1.5 dBFS. The result is a temporary MP3 that is
uploaded instead of the original file; the library itself stays untouched.

Why not ffmpeg's `loudnorm` filter: it upsamples to 192 kHz internally and needs
~11 s per 100 s of audio on the NAS (Pentium N3710) - measure + gain + encode
takes ~3.5 s for the same track. A track whose level already is within 1 LU of
the target and needs no limiting is uploaded as is, without re-encoding.

Configuration (environment):
  LOUDNORM=0          disable normalization entirely
  LOUDNORM_TARGET=-16 integrated loudness target in LUFS
  FFMPEG_BIN=...      ffmpeg binary (default: Synology's ffmpeg8 package, then ffmpeg7, then PATH)

If ffmpeg is missing or fails, the original file is uploaded and a warning is
logged - an upload must never fail just because normalization did.
"""

import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Tuple

logger = logging.getLogger(__name__)

# Newest SynoCommunity ffmpeg package first; ffmpeg7 only as fallback for older setups.
SYNOLOGY_FFMPEG = (
    Path("/var/packages/ffmpeg8/target/bin/ffmpeg"),
    Path("/var/packages/ffmpeg7/target/bin/ffmpeg"),
)

PEAK_LIMIT_DB = -1.5
# Within this distance of the target the track is uploaded unchanged.
TOLERANCE_LU = 1.0
# Below this the track is (nearly) silent - amplifying it would only raise noise.
SILENCE_LUFS = -60.0
MAX_GAIN_DB = 20.0

_INTEGRATED = re.compile(r"\bI:\s+(-?\d+(?:\.\d+)?) LUFS")
_PEAK = re.compile(r"\bPeak:\s+(-?(?:\d+(?:\.\d+)?|inf)) dBFS")


def _enabled() -> bool:
    return os.environ.get("LOUDNORM", "1").lower() not in ("0", "false", "no", "off")


def _ffmpeg() -> Optional[str]:
    configured = os.environ.get("FFMPEG_BIN")
    if configured:
        return configured
    for candidate in SYNOLOGY_FFMPEG:
        if candidate.exists():
            return str(candidate)
    return shutil.which("ffmpeg")


def _measure(ffmpeg: str, file: Path) -> Tuple[float, float]:
    """Integrated loudness (LUFS) and sample peak (dBFS) of the first audio stream."""
    result = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-nostdin", "-i", str(file),
            "-map", "0:a:0", "-af", "ebur128=framelog=quiet:peak=sample", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        timeout=600,
    )
    loudness = _INTEGRATED.findall(result.stderr)
    peak = _PEAK.findall(result.stderr)
    if result.returncode != 0 or not loudness or not peak:
        raise RuntimeError(result.stderr[-1000:])
    return float(loudness[-1]), float(peak[-1])


def _encode(ffmpeg: str, file: Path, out: Path, gain_db: float, limit: bool) -> None:
    filters = [f"volume={gain_db:.2f}dB"]
    if limit:
        filters.append(f"alimiter=limit={10 ** (PEAK_LIMIT_DB / 20):.4f}:level=false")
    result = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", str(file),
            "-map", "0:a:0", "-af", ",".join(filters),
            # compression_level 7 = LAME -q 7: about twice as fast as the default; at 192 kbit/s
            # inaudible, and tonies.de transcodes the upload again anyway.
            "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", "-compression_level", "7",
            str(out),
        ],
        capture_output=True,
        text=True,
        timeout=1800,
    )
    if result.returncode != 0 or not out.exists():
        raise RuntimeError(result.stderr[-1000:])


@contextmanager
def normalized(file: Path) -> Iterator[Path]:
    """Yield a loudness-normalized temporary copy of `file` (or `file` itself if none is needed)."""
    ffmpeg = _ffmpeg() if _enabled() else None
    if ffmpeg is None:
        if _enabled():
            logger.warning("Loudness normalization skipped for %s: no ffmpeg found", file.name)
        yield file
        return

    target = float(os.environ.get("LOUDNORM_TARGET", "-16"))
    tmp_dir = Path(tempfile.mkdtemp(prefix="loudnorm-"))
    # Keep the original stem - tonies.de shows nothing of it, but it makes logs readable.
    out = tmp_dir / f"{file.stem}.mp3"
    source = file
    started = time.monotonic()
    try:
        loudness, peak = _measure(ffmpeg, file)
        gain = max(-MAX_GAIN_DB, min(MAX_GAIN_DB, target - loudness))
        limit = peak + gain > PEAK_LIMIT_DB
        if loudness < SILENCE_LUFS:
            logger.info("Loudness normalization skipped for %s: silent (%.1f LUFS)", file.name, loudness)
        elif abs(gain) < TOLERANCE_LU and not limit:
            logger.info("Loudness of %s already %.1f LUFS, uploading original", file.name, loudness)
        else:
            _encode(ffmpeg, file, out, gain, limit)
            source = out
            logger.info(
                "Loudness-normalized %s from %.1f to %.0f LUFS (gain %+.1f dB%s) in %.1f s",
                file.name, loudness, target, gain, ", limited" if limit else "",
                time.monotonic() - started,
            )
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        logger.warning("Loudness normalization failed for %s, uploading original: %s", file.name, e)

    try:
        yield source
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
