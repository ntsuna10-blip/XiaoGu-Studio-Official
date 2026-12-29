"""Finished pictures keep their colours and finished sound keeps its bitrate.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
import io
import shutil
import subprocess

from PIL import Image, ImageCms
import pytest

from opendirector.media.image_normalize import _encode
from opendirector.media.processing import (
    AAC_BITRATE, BT709_FILTER, BT709_TAGS, encode_frames, frames_of, trim,
)

pytestmark = [pytest.mark.cpu, pytest.mark.requires_ffmpeg,
              pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'), reason='requires local FFmpeg')]
SKIN, LAMP = (200, 140, 120), (235, 170, 60)


def ffmpeg(*arguments):
    return subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, arguments)], check=True, capture_output=True).stdout


def card(path):
    image = Image.new('RGB', (1280, 720), SKIN)
    image.paste(LAMP, (640, 0, 1280, 720))
    image.save(path)
    return path


def as_shown(path):
    """What an HD player shows: BT.709 whether the file says so or not."""
    raw = ffmpeg('-i', path, '-frames:v', '1', '-vf', 'scale=in_color_matrix=bt709,format=rgb24', '-f', 'rawvideo', '-')
    return [tuple(raw[(360 * 1280 + x) * 3:][:3]) for x in (320, 960)]


def near(actual, expected, tolerance=3):
    return all(abs(a - b) <= tolerance for pair in zip(actual, expected, strict=True) for a, b in zip(*pair, strict=True))


def test_rendered_motion_pictures_keep_their_colours(tmp_path):
    """The exact options the motion renderer pipes its PNG frames through."""
    source, out = card(tmp_path / 'card.png'), tmp_path / 'motion.mp4'
    ffmpeg('-loop', '1', '-i', source, '-t', '0.2', '-vf', f'{BT709_FILTER},format=yuv420p', '-c:v', 'libx264', '-crf', '18', *BT709_TAGS, out)
    assert near(as_shown(out), [SKIN, LAMP]), as_shown(out)
    named = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                            'stream=color_range,color_space,color_transfer,color_primaries', '-of', 'csv=p=0', str(out)],
                           check=True, capture_output=True).stdout.decode().strip()
    assert named == 'tv,bt709,bt709,bt709'
    ffmpeg('-loop', '1', '-i', source, '-t', '0.2', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', tmp_path / 'before.mp4')
    assert not near(as_shown(tmp_path / 'before.mp4'), [SKIN, LAMP], 6)  # The shift this replaces is real.


@pytest.mark.parametrize('tagged', [True, False])
def test_composited_frames_return_through_the_matrix_they_came_from(tmp_path, tagged):
    source = tmp_path / 'source.mp4'
    ffmpeg('-loop', '1', '-i', card(tmp_path / 'card.png'), '-t', '0.2', '-vf', f'{BT709_FILTER},format=yuv420p', '-c:v', 'libx264', '-crf', '8',
           *(BT709_TAGS if tagged else ()), source)
    frames_of(source, tmp_path / 'frames')
    encode_frames(str(tmp_path / 'frames' / '%05d.png'), 25, tmp_path / 'out.mp4', source=source)
    assert near(as_shown(tmp_path / 'out.mp4'), as_shown(source)), (as_shown(tmp_path / 'out.mp4'), as_shown(source))


def test_trimmed_sound_keeps_the_finished_bitrate(tmp_path):
    source = tmp_path / 'source.mov'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=gray:s=64x64:d=3', '-f', 'lavfi', '-i', 'anoisesrc=d=3:c=pink:r=48000,aformat=channel_layouts=stereo',
           '-c:v', 'libx264', '-c:a', 'pcm_s16le', source)
    out = trim(source, 2, tmp_path / 'out.mp4')
    rate = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=bit_rate', '-of', 'csv=p=0', str(out)],
                              check=True, capture_output=True).stdout)
    assert AAC_BITRATE == '256k' and rate > 200_000


def test_reference_pictures_use_the_best_encoding_that_fits():
    image = Image.effect_noise((256, 256), 40).convert('RGB')
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    image.info['icc_profile'] = profile
    lossless = _encode(image, 'image/png', 10_000_000)
    assert lossless[0] == 'image/png' and Image.open(io.BytesIO(lossless[1])).tobytes() == image.tobytes()
    roomy = _encode(image, 'image/jpeg', 10_000_000)
    tight = _encode(image, 'image/jpeg', len(roomy[1]) - 1)
    assert roomy[0] == tight[0] == 'image/jpeg' and len(tight[1]) < len(roomy[1])
    for data in (lossless[1], roomy[1], tight[1]):
        assert Image.open(io.BytesIO(data)).info['icc_profile'] == profile
    assert _encode(image, 'image/jpeg', 10) is None
