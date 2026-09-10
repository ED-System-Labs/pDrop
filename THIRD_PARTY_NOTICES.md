# Third-party components

pDrop's own source is under the MIT license in `LICENSE`. Dependencies retain
their own licenses; pDrop's MIT license does not replace them.

The Windows build includes Python/Tk, yt-dlp, yt-dlp-ejs, FFmpeg/ffprobe, Deno,
and their dependencies. It preserves Conda package license files, build recipes
and package metadata in the portable folder's `third-party` directory.
`third-party/packages.json` records exact versions, build identifiers, licenses,
package URLs and hashes where provided by Conda.

- [Python license](https://docs.python.org/3/license.html)
- [yt-dlp licensing](https://github.com/yt-dlp/yt-dlp#license)
- [yt-dlp-ejs](https://github.com/yt-dlp/ejs)
- [FFmpeg legal information](https://ffmpeg.org/legal.html)
- [Deno license](https://github.com/denoland/deno/blob/main/LICENSE.md)

FFmpeg's applicable license depends on its build configuration and enabled
libraries. Before publishing a binary release, review the actual bundled
packages and provide the corresponding source/build materials required by their
licenses alongside the release. Package manifests and upstream links alone do
not replace source distribution obligations. The optional release workflow
creates a draft for this review; it never publishes the release automatically.
