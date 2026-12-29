"""Verify local reviewed artifacts before industrial screening.

This is a stricter opt-in entry point; identity/authenticity of the policy,
reviews, and CI snapshot remains the responsibility of the domain authority.
No networking, arbitrary code execution, or automatic engineering release.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from tensorbench.industrial_gate import screen

MAX_BYTES = 16 * 1024 * 1024


def _pointer(data, path):
    if not isinstance(path, str) or not path.startswith("/"):
        raise ValueError("absolute JSON pointer required")
    for part in path[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(data, list):
            if not part.isascii() or not part.isdecimal():
                raise ValueError("invalid array index")
            data = data[int(part)]
        elif isinstance(data, dict):
            data = data[part]
        else:
            raise ValueError("pointer not found")
    return data


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def _bad_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def _load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=_unique_pairs, parse_constant=_bad_constant)


def _verify(policy, contract, review, root):
    binding = contract["evidence"]
    relative = Path(review["evidence_uri"])
    if relative.is_absolute() or ".." in relative.parts or ":" in str(relative):
        raise ValueError("unsafe evidence path")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("evidence outside root")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("evidence too large")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != review["evidence_sha256"]:
        raise ValueError("evidence hash mismatch")
    record = json.loads(data, object_pairs_hook=_unique_pairs, parse_constant=_bad_constant)
    if _pointer(record,binding["revision_pointer"]) != policy["revision"]:
        raise ValueError("artifact revision mismatch")
    # Domain-approved exact scope identity (case, hull, mesh, etc.).
    if not binding["match"]:
        raise ValueError("empty artifact scope binding")
    for pointer, value in binding["match"].items():
        if _pointer(record,pointer) != value:
            raise ValueError("artifact scope mismatch")
    verdict = _pointer(record,binding["verdict_pointer"])
    if verdict not in ("pass","passed"):
        raise ValueError("artifact verdict not passing")
    if set(binding["metric_pointers"]) != set(contract.get("metrics",{})):
        raise ValueError("metric binding incomplete")
    for metric, pointer in binding["metric_pointers"].items():
        value = _pointer(record,pointer)
        reported = review.get("metrics",{}).get(metric)
        if type(value) not in (int,float) or not math.isfinite(value) or type(reported) not in (int,float) or value != reported:
            raise ValueError("artifact metric mismatch: "+metric)


def _ci(policy, snapshot):
    required = policy.get("required_ci_workflows")
    if not isinstance(required, list) or not required or len(set(required)) != len(required):
        return "unknown"
    if not snapshot or snapshot.get("project") != policy["project"] or snapshot.get("revision") != policy["revision"]:
        return "unknown"
    for name in required:
        matches = [r for r in snapshot.get("runs",[]) if r.get("name")==name]
        if len(matches)!=1:
            return "unknown"
        r=matches[0]
        if r.get("head_sha")!=policy["revision"] or type(r.get("id")) is not int or r["id"]<=0:
            return "unknown"
        if r.get("status")!="completed":
            return "pending"
        if r.get("conclusion")!="success":
            return "failure"
    return "success"


def verify_and_screen(policy,reviews,ci_snapshot,evidence_root):
    root=Path(evidence_root).resolve(strict=True)
    verified=[]
    errors={}
    for review in reviews:
        item=dict(review)
        key=item["criterion"]
        if item.get("verdict")=="pass":
            try:
                _verify(policy,policy["criteria"][key],item,root)
            except (OSError,ValueError,KeyError,IndexError,TypeError) as exc:
                errors[key]=str(exc)
                item["verdict"]="withheld"
        verified.append(item)
    result=screen(policy,verified,_ci(policy,ci_snapshot))
    result["artifact_errors"]=errors
    result["verification_mode"]="local_sha256_and_policy_bound_json"
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy",type=Path)
    parser.add_argument("reviews",type=Path)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--ci-snapshot",type=Path)
    parser.add_argument("--target",type=int,choices=range(1,6),default=3)
    args=parser.parse_args()
    result=verify_and_screen(_load(args.policy),_load(args.reviews),_load(args.ci_snapshot) if args.ci_snapshot else None,args.root)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result["screened_level"]>=args.target else 1

if __name__=="__main__":
    raise SystemExit(main())
