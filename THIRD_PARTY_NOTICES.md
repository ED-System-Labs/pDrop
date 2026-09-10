# Third-party components

pDrop's own source is under the MIT license in `LICENSE`. Dependencies retain their own licenses; pDrop's MIT license does not replace them.

The Windows build includes Python/Tk, yt-dlp, yt-dlp-ejs, FFmpeg/ffprobe, Deno, and their required runtime components inside the single `pDrop.exe`. PyInstaller extracts bundled runtime files to a private temporary location while the app is running; users do not need to keep separate DLLs, tools, or an `_internal` folder beside the executable.

Dependency license/provenance information is collected during the build and embedded with the packaged application rather than exposed as dozens of files beside `pDrop.exe`.

- [Python license](https://docs.python.org/3/license.html)
- [yt-dlp licensing](https://github.com/yt-dlp/yt-dlp#license)
- [yt-dlp-ejs](https://github.com/yt-dlp/ejs)
- [FFmpeg legal information](https://ffmpeg.org/legal.html)
- [Deno license](https://github.com/denoland/deno/blob/main/LICENSE.md)

FFmpeg's applicable license depends on its build configuration and enabled libraries. Before publishing a binary release, review the actual bundled packages and provide any corresponding source/build materials required by their licenses. The optional release workflow creates a draft for this review; it never publishes the release automatically.
