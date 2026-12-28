"""Spoken rehearsal targets, assuming about two words per second."""
import re
from typing import NamedTuple


class Plan(NamedTuple):
    seconds: int
    structure: str


def plan(question, kind="conceptual", followup=False):
    q = question.lower().strip()
    if re.search(r"\b(?:briefly|in brief|short answer|one sentence|one line)\b", q):
        return Plan(15, "Give the direct answer in one sentence.")
    if re.search(r"tell me about yourself|introduce yourself|self.introduction", q):
        return Plan(45, "State your current role or education, one relevant project contribution and why this role fits. Skip unsupported claims.")
    if re.search(r"\b(?:in depth|deep dive|in detail|step.by.step|system design|architecture|design a|design an)\b", q):
        return Plan(90, "State the goal, walk through the flow, explain one trade-off and how to verify the result.")
    if kind == "behavioral" or re.search(r"\b(?:tell me about a time|challenge you faced|your project)\b", q):
        return Plan(75, "Give the situation and task briefly. Focus on your specific action, why you chose it and the verified result.")
    if re.search(r"\b(?:compare|difference|versus|vs|distinguish|differentiate)\b", q):
        return Plan(45, "State the distinction first. Use one shared example for all items and show what changes.")
    if q.count("?") > 1 or re.search(r"\b(?:how would|how do|how does|what happens|why|explain|and how)\b", q):
        return Plan(60, "Answer each part in order. Explain the mechanism, one example and the consequence or failure path.")
    if followup:
        return Plan(20, "Answer the new point only. Skip the earlier definition.")
    return Plan(30, "Give a complete definition, one useful detail and a concrete example with its result.")


def coach(system, question, kind, analysis, mode):
    if (mode != "auto" or analysis.requires_code or kind not in {"conceptual", "behavioral"}
            or "8-14 words per line" in system):
        return system
    target = plan(question, kind, analysis.followup)
    system = re.sub(r"For complex questions aim for [^.]+\. Simple answers can be shorter\. |"
                    r"Aim for 60-90 words\. |Hard minimum 130 words[^.]+\.", "", system)
    return (system + "\nSpoken answer plan: " + target.structure +
            f" Aim for at most {target.seconds * 2} words. Stop earlier when complete. "
            "Override conflicting templates for explicit length requests. Never mention the time or word target.")
