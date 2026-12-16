"""One thing of the build that pyproject.toml cannot say: the package holds the frame of the
Sentier sites, which a page of its own wears (`page.FRAME`, `page.frame()`).

The frame's files are copies that scripts/shared_files.py took from sentier-bafu into site/
and recorded in site/shared.json, and they stay the one copy here: the build copies them
into the package as they are, byte for byte, under sentier_diagnostics/page/frame/.
MANIFEST.in brings them into the source distribution, so that a wheel built from it holds
them too. An editable install reads them from site/.
"""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

#: The files of the frame, in site/ here and in page/frame/ in the package. The same as
#: `page.FRAME`; a test holds the two together.
FRAME = ("style.css", "assets/nunito-latin.woff2", "assets/OFL.txt")


class BuildWithFrame(build_py):
    def run(self):
        super().run()
        if self.editable_mode:
            return
        for name in FRAME:
            target = Path(self.build_lib, "sentier_diagnostics", "page", "frame", name)
            self.mkpath(str(target.parent))
            self.copy_file(str(Path("site", name)), str(target), preserve_mode=False)


setup(cmdclass={"build_py": BuildWithFrame})
