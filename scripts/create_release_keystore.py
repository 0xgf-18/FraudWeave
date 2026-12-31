"""Create the permanent ScamStop release keystore outside the repository.

Never prints passwords. Refuses to overwrite an existing keystore or property file.
"""

from __future__ import annotations

import json
import secrets
import string
import subprocess
import sys
from pathlib import Path

BASE = Path.home() / ".scamstop-release"
KEYSTORE = BASE / "scamstop-release.p12"
PROPS = BASE / "keystore.properties"
ALIAS = "scamstop-release"


def main() -> int:
    BASE.mkdir(parents=True, exist_ok=True)
    if KEYSTORE.exists() or PROPS.exists():
        print(json.dumps({"status": "already_exists", "keystore": str(KEYSTORE)}))
        return 0
    alphabet = string.ascii_letters + string.digits
    password = "".join(secrets.choice(alphabet) for _ in range(48))
    dname = "CN=ScamStop Release, OU=Mobile, O=ScamStop, L=Karachi, ST=Sindh, C=PK"
    cmd = [
        "keytool", "-genkeypair", "-v", "-storetype", "PKCS12",
        "-keystore", str(KEYSTORE), "-alias", ALIAS,
        "-keyalg", "RSA", "-keysize", "4096", "-validity", "10000",
        "-storepass", password, "-keypass", password, "-dname", dname,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr)
        return result.returncode
    props = (
        f"storeFile={KEYSTORE.as_posix()}\n"
        f"storePassword={password}\n"
        f"keyAlias={ALIAS}\n"
        f"keyPassword={password}\n"
    )
    PROPS.write_text(props, encoding="utf-8")
    try:
        PROPS.chmod(0o600)
    except OSError:
        pass
    print(json.dumps({"status": "created", "keystore": str(KEYSTORE), "properties": str(PROPS)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
