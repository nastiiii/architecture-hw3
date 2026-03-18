from pathlib import Path

from grpc_tools import protoc
import grpc_tools


ROOT = Path(__file__).resolve().parent.parent
PROTO_DIR = ROOT / "proto"
OUT_DIR = ROOT
GRPC_INCLUDE = Path(grpc_tools.__file__).resolve().parent / "_proto"

result = protoc.main(
    [
        "",
        f"-I{PROTO_DIR}",
        f"-I{GRPC_INCLUDE}",
        f"--python_out={OUT_DIR}",
        f"--grpc_python_out={OUT_DIR}",
        str(PROTO_DIR / "flight.proto"),
    ]
)

if result != 0:
    raise SystemExit(result)
