"""Resolve and verify the frozen source without extracting executables."""

import fnmatch
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

from .catalog import labs

ROOT = Path(__file__).resolve().parents[1]
FILENAME = "计网实验_冻结源码与证据.zip"
ARCHIVE_SHA256 = "606f365747a6ef310d1a3859d775f41baee4ffcca282bfda66d02ece654f95ae"


def archive_path():
    configured = os.getenv("NETLAB_ARCHIVE")
    paths = (
        [Path(configured)]
        if configured
        else [ROOT / "data" / FILENAME, ROOT.parent / "实验成果_定稿" / FILENAME]
    )
    for path in paths:
        if path.is_file():
            return path
    raise FileNotFoundError(f"找不到 {FILENAME}，请指定 NETLAB_ARCHIVE")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(z):
    return {
        name: checksum
        for line in z.read("SHA256SUMS.txt").decode("utf-8-sig").splitlines()
        if line.strip()
        for checksum, name in [line.split("  ", 1)]
    }


def select(z, patterns):
    names = set()
    for pattern in patterns:
        matched = fnmatch.filter(z.namelist(), pattern)
        if not matched:
            raise ValueError(f"课程证据未匹配：{pattern}")
        names.update(matched)
    return sorted(names)


def audit():
    path = archive_path()
    with path.open("rb") as handle:
        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
    if checksum != ARCHIVE_SHA256:
        raise ValueError("课程冻结包 SHA-256 不一致")
    with ZipFile(path) as z:
        sums = manifest(z)
        for name, expected in sums.items():
            if digest(z.read(name)) != expected:
                raise ValueError(f"成员核验失败：{name}")
        aliases = json.loads(z.read("归档索引.json").decode("utf-8-sig"))[
            "相同内容的历史路径"
        ]
        if any(name not in sums for name in aliases.values()):
            raise ValueError("历史路径无对应证据")
        return {
            "archive": FILENAME,
            "sha256": checksum,
            "verified_members": len(sums),
            "historical_aliases": aliases,
            "lessons": {lab["id"]: select(z, lab["evidence"]) for lab in labs()},
        }


def read_evidence(lab):
    path=archive_path()
    with path.open("rb") as handle:
        if hashlib.file_digest(handle,"sha256").hexdigest()!=ARCHIVE_SHA256:
            raise ValueError("教师归档的 SHA-256 不匹配")
        handle.seek(0)
        with ZipFile(handle) as z:
            sums=manifest(z)
            selected={}
            for name in select(z,lab["evidence"]):
                data=z.read(name)
                if digest(data)!=sums.get(name):
                    raise ValueError("归档成员散列不匹配")
                selected[name]=data
            return selected
