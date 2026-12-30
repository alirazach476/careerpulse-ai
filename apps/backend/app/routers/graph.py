"""Skill graph and career-transition graph (read-only, public). Built by data_platform.analytics.graph from the stored ads."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from .. import db

router = APIRouter(prefix="/api/v1/graph", tags=["graph"])
NOTE = "Links mean skills named in the same ads, or roles whose ads ask for alike skills. They are not observed career moves: no data on people changing jobs is held."


@router.get("/skills")
def skills() -> dict[str, Any]:
    return _skills()


@db.cached
def _skills() -> dict[str, Any]:
    return {"items": db.rows("SELECT k.name, k.category, c.cluster, c.label AS cluster_label FROM nlp.skill k JOIN wh.skill_cluster c USING (skill_id) ORDER BY k.name"), "note": NOTE}


@router.get("/skills/{name}")
def skill(name: str, limit: Annotated[int, Query(ge=3, le=40)] = 20) -> dict[str, Any]:
    return _skill(name, limit)


@db.cached
def _skill(name: str, limit: int) -> dict[str, Any]:
    me = db.rows("SELECT k.skill_id, k.name, k.category, c.cluster, c.label FROM nlp.skill k JOIN wh.skill_cluster c USING (skill_id) WHERE k.name = %(n)s", {"n": name})
    if not me: raise HTTPException(404, "No such skill.")
    m = me[0]
    near = db.rows("""SELECT k.name, k.category, e.together, e.lift::float8 AS lift, e.npmi::float8 AS npmi, c.cluster FROM wh.skill_edge e
                      JOIN nlp.skill k ON k.skill_id = CASE WHEN e.skill_a = %(i)s THEN e.skill_b ELSE e.skill_a END JOIN wh.skill_cluster c ON c.skill_id = k.skill_id
                      WHERE %(i)s IN (e.skill_a, e.skill_b) ORDER BY e.npmi DESC LIMIT %(l)s""", {"i": m["skill_id"], "l": limit})
    ids = db.rows("SELECT k.name FROM wh.skill_cluster c JOIN nlp.skill k USING (skill_id) WHERE c.cluster = %(c)s", {"c": m["cluster"]})
    return {"skill": m["name"], "category": m["category"], "cluster": m["cluster"], "cluster_label": m["label"], "cluster_size": len(ids), "related": near,
            "notes": [NOTE, "Strength is normalised pointwise mutual information (0 = no link, 1 = always together); lift says how many times more often than chance two skills share an ad."]}


@router.get("/roles")
def roles(search: Annotated[str | None, Query(min_length=2, max_length=60)] = None) -> dict[str, Any]:
    return _roles(search)


@db.cached
def _roles(search: str | None) -> dict[str, Any]:
    rows = db.rows("""SELECT p.name AS key, p.label, p.ads_with_skills AS ads FROM wh.career_path p WHERE p.kind = 'role' AND EXISTS (SELECT 1 FROM wh.role_neighbor n WHERE n.role_key = p.name)
                      AND (%(s)s::text IS NULL OR p.label ILIKE %(like)s) ORDER BY p.ads_with_skills DESC LIMIT 60""", {"s": search, "like": f"%{search}%"})
    return {"items": rows}


@router.get("/roles/{key}")
def role(key: str) -> dict[str, Any]:
    return _role(key)


@db.cached
def _role(key: str) -> dict[str, Any]:
    me = db.rows("SELECT name, label, ads_with_skills, pay FROM wh.career_path WHERE kind = 'role' AND name = %(k)s", {"k": key})
    if not me: raise HTTPException(404, "No such role.")
    def sk(k: str) -> dict[str, float]:
        return {r["skill"]: r["share"] for r in db.rows("""SELECT n.name AS skill, s.ads::float8 / p.ads_with_skills AS share FROM wh.career_path_skill s JOIN wh.career_path p USING (kind, name) JOIN nlp.skill n USING (skill_id)
                                                              WHERE s.kind = 'role' AND s.name = %(k)s""", {"k": k})}
    mine = sk(key); out = []
    for n in db.rows("""SELECT x.neighbor_key AS key, p.label, p.ads_with_skills AS ads, p.pay, x.cosine::float8 AS similarity, x.shared FROM wh.role_neighbor x JOIN wh.career_path p ON p.kind = 'role' AND p.name = x.neighbor_key
                        WHERE x.role_key = %(k)s ORDER BY x.cosine DESC LIMIT 12""", {"k": key}):
        theirs = sk(n["key"])
        # skills this role's ads ask for often (7% or more of its ads) that the starting role's ads rarely ask for (under 3%)
        add = sorted(((s, v) for s, v in theirs.items() if v >= 0.07 and mine.get(s, 0) < 0.03), key=lambda x: -x[1])[:8]
        have = sorted(((s, min(v, mine[s])) for s, v in theirs.items() if s in mine and min(v, mine[s]) >= 0.07), key=lambda x: -x[1])[:8]
        out.append({**n, "to_add": [{"skill": s, "share": v} for s, v in add], "already_shared": [{"skill": s, "share": v} for s, v in have]})
    return {"role": me[0]["label"], "key": key, "ads": me[0]["ads_with_skills"], "pay": me[0]["pay"], "neighbours": out,
            "notes": [NOTE, "'Skills to add' are named by 7% or more of the neighbour's ads and under 3% of this role's ads. They show the difference between two skill profiles; they are not a hiring requirement.",
                      "Similarity is a cosine between skill profiles that gives little weight to skills nearly every ad names (communication, teamwork)."]}


@router.get("/role-map")
def role_map(top: Annotated[int, Query(ge=20, le=120)] = 70) -> dict[str, Any]:
    return _map(top)


@db.cached
def _map(top: int) -> dict[str, Any]:
    nodes = db.rows("""SELECT p.name AS key, p.label, p.ads_with_skills AS ads, f.field FROM wh.career_path p JOIN wh.role_field f ON f.role_key = p.name WHERE p.kind = 'role' ORDER BY p.ads_with_skills DESC LIMIT %(t)s""", {"t": top})
    keys = [n["key"] for n in nodes]
    links = db.rows("""SELECT role_key AS a, neighbor_key AS b, cosine::float8 AS similarity FROM wh.role_neighbor WHERE role_key = ANY(%(k)s) AND neighbor_key = ANY(%(k)s) AND role_key < neighbor_key AND cosine >= 0.6""", {"k": keys})
    return {"nodes": nodes, "links": links, "notes": [NOTE, f"The {top} roles with most ads; a line joins two roles whose skill profiles have a cosine similarity of 0.6 or more. Colour is the job field most titles of the role fall in."]}
