"""Read-only connection to Hypha's documented HTTP service interface."""
from __future__ import annotations

import copy
import json
import os
import re
import ssl
from urllib.parse import quote

import httpx2
import jsonschema
import truststore

DEFAULT_BASE = "https://hypha.aicell.io/ws-user-anonymouz-calm-behavior-76203131/services"
DISCOVERY_PAGE = "https://hypha.aicell.io/ws-user-anonymouz-nice-deltadromeus-94456958/apps/research-navigator/"
ALLOWED = {
    "eric-hub": {"about", "find_technology", "technologies_in", "who_to_ask", "nodes_in", "funding", "training", "repositories", "structure", "vocabulary", "questions"},
    **{node: {"about", "offers", "funding_for_access"} for node in ("node-sweden", "node-france", "node-czech-republic")},
}
# Proposal history is evidence about decisions, never replacement service facts.
for _methods in ALLOWED.values():
    _methods.add("proposals")


class HyphaError(RuntimeError):
    pass


def decode_result(value):
    # Hypha wraps these services' JSON strings in an outer JSON response.
    for _ in range(3):
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            break
    return value


def source_links(value):
    """Collect only explicit provenance fields, not arbitrary URLs in prose."""
    found = {}
    if isinstance(value, dict):
        source = value.get("source")
        if isinstance(source, dict):
            url = source.get("url", "")
            if isinstance(url, str) and url.startswith("https://"):
                found[url] = source.get("name") or url
        for item in value.values():
            found.update(source_links(item))
    elif isinstance(value, list):
        for item in value:
            found.update(source_links(item))
    return found


class HyphaKnowledge:
    def __init__(self, base_url=None, client=None):
        self.base_url = (base_url or os.getenv("HYPHA_SERVICES_URL") or DEFAULT_BASE).rstrip("/")
        if not self.base_url.startswith("https://"):
            raise HyphaError("HYPHA_SERVICES_URL must use HTTPS.")
        self.client = client or httpx2.Client(
            timeout=25, verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), follow_redirects=False,
        )
        self.tools = {}
        self.proposal_schemas = {}
        self.connection_notice = None

    def close(self):
        self.client.close()

    def request_url(self, name, arguments):
        tool = self.tools[name]
        url = self.base_url + "/" + quote(tool["service"], safe="") + "/" + quote(tool["method"], safe="")
        query = str(httpx2.QueryParams(arguments or {}))
        return url + ("?" + query if query else "")

    def _get(self, path="", arguments=None):
        return self._request("GET", path, arguments)

    def _request(self, method, path="", arguments=None):
        try:
            if method == "POST":
                response = self.client.post(self.base_url + path, json=arguments or {})
            else:
                response = self.client.get(self.base_url + (path or "/"), params=arguments or {})
            response.raise_for_status()
            if len(response.content) > 2_000_000:
                raise HyphaError("Service response exceeded the size limit.")
            value = decode_result(response.json())
            if isinstance(value, dict) and (value.get("success") is False or value.get("error")):
                raise HyphaError("The Hypha service reported a failure.")
            return value
        except httpx2.HTTPStatusError as exc:
            raise HyphaError(f"Hypha returned HTTP {exc.response.status_code}. Check that the POC services are online.") from None
        except (httpx2.RequestError, ValueError):
            raise HyphaError("Could not read the Hypha service. Check the URL, network, and Windows certificates.") from None

    def discover(self):
        try:
            services = self._get()
        except HyphaError:
            services = []
        has_hub = isinstance(services, list) and any(service.get("id", "").split(":")[-1] == "eric-hub" for service in services)
        if not has_hub and self.base_url.startswith("https://hypha.aicell.io/"):
            # Read the explicit BASE assignment in the user-supplied POC; never execute page code.
            try:
                response = self.client.get(DISCOVERY_PAGE)
                response.raise_for_status()
                html = response.text if len(response.content) < 1_000_000 else ""
                match = re.search(r'''const\s+BASE\s*=\s*["'](https://hypha\.aicell\.io/ws-[A-Za-z0-9_-]+)["']''', html)
                if match:
                    previous = self.base_url
                    self.base_url = match[1] + "/services"
                    candidate = self._get()
                    if isinstance(candidate, list) and any(service.get("id", "").split(":")[-1] == "eric-hub" for service in candidate):
                        services = candidate
                        self.connection_notice = "Reconnected to the current public services advertised by the POC page."
                    else:
                        self.base_url = previous
            except (httpx2.HTTPError, HyphaError):
                pass
        if not isinstance(services, list):
            raise HyphaError("Expected a list of public Hypha services.")
        tools = {}
        for service in services:
            service_id = service.get("id", "").split(":")[-1]
            if service_id not in ALLOWED:
                continue
            for method, definition in (service.get("service_schema") or {}).items():
                if method == "propose_change":
                    self.proposal_schemas[service_id] = copy.deepcopy(definition.get("function", {}).get("parameters", {}))
                if method not in ALLOWED[service_id]:
                    continue
                function = definition.get("function", {})
                parameters = copy.deepcopy(function.get("parameters", {"type": "object", "properties": {}}))
                parameters["additionalProperties"] = False
                name = service_id.replace("-", "_") + "__" + method
                tools[name] = {
                    "name": name, "service": service_id, "method": method,
                    "description": f"{service_id}: {function.get('description', method)}",
                    "parameters": parameters,
                }
        if "eric_hub__about" not in tools:
            raise HyphaError("The eric-hub service is unavailable. The anonymous POC workspace may have expired or moved.")
        self.tools = tools
        return list(tools.values())

    def call(self, name, arguments):
        tool = self.tools.get(name)
        if not tool or tool["method"] not in ALLOWED.get(tool["service"], set()):
            raise HyphaError("This tool is not an allowed read-only knowledge operation.")
        try:
            jsonschema.validate(arguments, tool["parameters"])
        except jsonschema.ValidationError:
            raise HyphaError("Tool arguments do not match the service's schema.") from None
        if any(isinstance(v, (dict, list)) for v in arguments.values()):
            raise HyphaError("This HTTP connection supports scalar tool arguments only.")
        path = "/" + quote(tool["service"], safe="") + "/" + quote(tool["method"], safe="")
        return self._get(path, arguments)

    def submit_proposal(self, draft):
        """Explicit UI action only. Never expose this operation to the model."""
        owner = draft.get("owner")
        if draft.get("service_base_url") and draft["service_base_url"] != self.base_url:
            raise HyphaError("The services moved since this draft was prepared. Refresh the evidence and owner review before submitting.")
        if owner not in self.proposal_schemas:
            raise HyphaError("This owner has no discovered proposal endpoint.")
        payload = {key: draft[key] for key in ("record_id", "field", "proposed_value", "reason")}
        payload["reason"] += "\nGap classification: " + draft.get("gap_type", "unclassified") + ". Evidence: " + ", ".join(draft.get("evidence_urls", []))
        if draft.get("evidence"):
            payload["reason"] += "\nNew public evidence (unapproved; owner must assess whether each quote supports the proposed value): " + json.dumps(draft["evidence"], ensure_ascii=False)
        if draft.get("requires_schema_review"):
            payload["reason"] += "\nPrerequisite: shared schema review/approval before this value can be represented."
        payload["proposed_by"] = "Research Navigator local agent"
        try:
            jsonschema.validate(payload, self.proposal_schemas[owner])
        except jsonschema.ValidationError:
            raise HyphaError("Proposal does not match the owner's schema.") from None
        # Avoid duplicates already waiting, approved or rejected at this owner.
        existing = self.call(owner.replace("-", "_") + "__proposals", {})
        rows = existing if isinstance(existing, list) else existing.get("proposals", []) if isinstance(existing, dict) else []
        for row in rows:
            if all(row.get(k) == payload[k] for k in ("record_id", "field", "proposed_value")):
                return {"duplicate": True, "proposal": row}
        return self._request("POST", "/" + quote(owner, safe="") + "/propose_change", payload)
