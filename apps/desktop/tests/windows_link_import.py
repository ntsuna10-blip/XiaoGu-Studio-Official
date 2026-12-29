"""Offline Windows runtime check. Run with the packaged python.exe -I -B."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from opendirector.media.download_worker import Rejected, fetch
from yt_dlp import YoutubeDL
import yt_dlp
from yt_dlp.extractor.dailymotion import DailymotionIE, DailymotionPlaylistIE
from yt_dlp.extractor.videa import VideaIE
from yt_dlp.extractor.ximalaya import VideaIE as XimalayaHelper
from yt_dlp.networking import Response


class WindowsLinkImport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.args = dict(folder=folder.name, maxBytes=10_000_000, maxSeconds=60, format='best')

    def test_unsupported_before_network(self):
        urls = [
            'https://abema.tv/video/episode/example',
            'https://www.dailymotion.com/video/x123',
            'https://www.dangalplay.com/shows/demo/sample',
            'https://loco.com/stream/example',
            'https://www.nfl.com/videos/example',
            'https://shahid.mbc.net/en/shows/sample/episode-123',
            'https://ici.tou.tv/example',
            'https://videa.hu/player?v=abc',
            'https://weverse.io/example/live/1-123',
            'https://wykop.pl/link/123/example/komentarz/456',
        ]
        with patch.object(YoutubeDL, 'urlopen', side_effect=AssertionError('unexpected network')) as network:
            for url in urls:
                with self.subTest(url=url), self.assertRaises(Rejected) as error:
                    fetch(dict(self.args, url=url), yt_dlp)
                self.assertEqual(error.exception.code, 'url_import_unsupported')
            network.assert_not_called()

    def test_embeds_and_shared_helper(self):
        page = 'https://example.org/'
        for html in (
            '<iframe src="https://www.dailymotion.com/embed/video/x123"></iframe>',
            'DM.player("player", {video: "x123"});',
            '<script src="https://geo.dailymotion.com/player/ab.js" data-video="x123"></script>',
        ):
            urls = list(DailymotionIE._extract_embed_urls(page, html))
            self.assertTrue(urls and all(DailymotionIE.suitable(url) for url in urls))
        html = '<iframe src="https://www.dailymotion.com/widget/jukebox?list[]=/playlist/x123/"></iframe>'
        self.assertEqual(list(DailymotionPlaylistIE._extract_embed_urls(page, html)), ['//dailymotion.com/playlist/x123'])
        self.assertIs(XimalayaHelper, VideaIE)
        self.assertTrue(callable(XimalayaHelper.rc4))

    def test_other_extractor_import(self):
        # Only the HTTP transport is replaced. Use the upstream synthetic smoke video.
        media = (Path(__file__).resolve().parents[3] / 'tests/fixtures/timeline-text/visual-a.mp4').read_bytes()
        url = 'https://example.org/sample.mp4'
        data = json.dumps(dict(status=2, title='Sample', files={'mp4': {'url': url, 'size': len(media)}})).encode()

        def respond(req):
            body = {'https://ajax.streamable.com/videos/sample': data, url: media}[req.url]
            return Response(io.BytesIO(body), req.url, {'Content-Length': str(len(body)),
                            'Content-Type': 'video/mp4' if req.url == url else 'application/json'})

        with patch.object(YoutubeDL, 'urlopen', side_effect=respond):
            result = fetch(dict(self.args, url='https://streamable.com/sample'), yt_dlp)
        self.assertEqual(result['site'], 'Streamable')
        self.assertEqual(Path(result['path']).read_bytes(), media)


if __name__ == '__main__':
    unittest.main()
