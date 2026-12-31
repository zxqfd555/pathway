FROM python:3.13-slim

# Pin the source while the Drive shortcut fix below is needed.
ADD --checksum=sha256:78a3f23d1d6c76fcd9ba02eeae3cab9182859c1ca7f6043d61f327f699d917c1 \
    https://codeload.github.com/brekkylab/backlot/tar.gz/2e37ae32c95c1e60af50ab394ea651aeab57cf10 /tmp/backlot.tar.gz
RUN pip install --no-cache-dir /tmp/backlot.tar.gz

# Drive omits size for shortcuts. Backlot currently sets it for every non-folder.
# https://developers.google.com/workspace/drive/api/reference/rest/v3/files
RUN python - <<'PY'
import sysconfig
from pathlib import Path

router = Path(sysconfig.get_path("purelib")) / "backlot/routers/google.py"
source = router.read_text()
condition = "if not is_folder:"
replacement = 'if not is_folder and mime != "application/vnd.google-apps.shortcut":'
assert source.count(condition) == 1
router.write_text(source.replace(condition, replacement))
PY

ENV BACKLOT_TELEMETRY=0
COPY seed.py /seed.py
