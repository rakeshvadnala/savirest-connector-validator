#!/usr/bin/env python3
"""
savirest.py - create, validate, parse and format Saviynt EIC REST connector JSON.

Covers every JSON parameter in the Saviynt "Developers Handbook for REST Integration":
ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG,
the provisioning JSONs (Create/Update/Enable/Disable/Remove Account, Add/Remove Access,
UpdateUser, ChangePass) and the ticket JSONs (CreateTicket, TicketStatus).

Standard library only. Python 3.8+.

Commands
  validate  FILE... [--type T] [--connection CONN.json] [--json] [--strict] [--repair]
  format    FILE [--type T] [--indent N | --minify] [--repair] [--pack-params | --unpack-params]
            [-o OUT | --in-place]
  summary   FILE [--type T]                 human-readable breakdown of what the JSON does
  scaffold  TEMPLATE [-o OUT]               print a starter template (see `scaffold --list`)
  types                                      list supported JSON types

Exit codes: 0 = no errors, 1 = validation errors (or warnings with --strict), 2 = unparseable/usage.
"""
import argparse
import difflib
import json
import os
import re
import sys

VERSION = "0.1.0"

# --------------------------------------------------------------------------------------
# Reference data (from the handbook)
# --------------------------------------------------------------------------------------

TYPES = {
    "ConnectionJSON": "Authentication definitions (authentications.<name>)",
    "ImportAccountEntJSON": "Account / entitlement / mapping / owner import",
    "ImportUserJSON": "User import (single call or multiCall)",
    "StatusThresholdConfig": "STATUS_THRESHOLD_CONFIG connection parameter",
    "CreateAccountJSON": "Create account (requires accountIdPath)",
    "UpdateAccountJSON": "Update account attributes",
    "EnableAccountJSON": "Enable account",
    "DisableAccountJSON": "Disable account",
    "RemoveAccountJSON": "Remove / delete account",
    "AddAccessJSON": "Add entitlement to account (call name = entitlement type)",
    "RemoveAccessJSON": "Remove entitlement from account (call name = entitlement type)",
    "ChangePassJSON": "Change password",
    "UpdateUserJSON": "Update user (actions.<action>.call[])",
    "CreateTicketJSON": "Create ticket in an ITSM tool",
    "TicketStatusJSON": "Fetch ticket status",
    "ProvisioningJSON": "Generic provisioning call list (type not specified)",
    "Fragment": "A snippet: pagination, colsToPropsMap, successResponses, statusConfig, http, ...",
}
FRAGMENT_KEYS = ["httpContentType", "pagination", "colsToPropsMap", "responseColsToPropsMap", "successResponses", "unsuccessResponses",
                 "statusConfig", "http", "entThresholdValue", "inputParams"]
TYPE_ALIASES = {t.lower(): t for t in TYPES}
TYPE_ALIASES.update({
    "connection": "ConnectionJSON", "conn": "ConnectionJSON",
    "import": "ImportAccountEntJSON", "importaccountent": "ImportAccountEntJSON", "accountimport": "ImportAccountEntJSON",
    "importuser": "ImportUserJSON", "userimport": "ImportUserJSON",
    "status_threshold_config": "StatusThresholdConfig", "statusthreshold": "StatusThresholdConfig", "threshold": "StatusThresholdConfig",
    "createaccount": "CreateAccountJSON", "updateaccount": "UpdateAccountJSON", "enableaccount": "EnableAccountJSON",
    "disableaccount": "DisableAccountJSON", "removeaccount": "RemoveAccountJSON", "addaccess": "AddAccessJSON",
    "removeaccess": "RemoveAccessJSON", "changepass": "ChangePassJSON", "changepassword": "ChangePassJSON",
    "updateuser": "UpdateUserJSON", "createticket": "CreateTicketJSON", "ticketstatus": "TicketStatusJSON",
    "provisioning": "ProvisioningJSON", "fragment": "Fragment", "snippet": "Fragment",
})
PROVISIONING_TYPES = {"CreateAccountJSON", "UpdateAccountJSON", "EnableAccountJSON", "DisableAccountJSON",
                      "RemoveAccountJSON", "AddAccessJSON", "RemoveAccessJSON", "ChangePassJSON",
                      "ProvisioningJSON", "CreateTicketJSON", "TicketStatusJSON"}

DATA_TYPES = ["char", "date", "bool", "listAsString", "boolList", "json", "ufjson", "ufchar", "epochdate"]
HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "GETWITHBODY", "DELETEWITHBODY"]
IMPORT_PROCESSING = ["SequentialAndIterative"]
MAPPING_PROCESSING = ["acctToEntMapping", "entToAcctMapping", "httpEntToAcct", "httpAcctToEnt", "http"]
AUTH_TYPES = {"oauth2": "oauth2", "basic": "Basic", "basicwithaccesstoken": "BasicWithAccessToken",
              "basicwithhmac": "BasicWithHmac", "hmac": "HMAC", "cookies": "cookies",
              "signedheaders": "SignedHeaders", "jwt": "Jwt"}

AUTH_KEYS = ["authType", "url", "httpMethod", "httpParams", "httpHeaders", "httpContentType", "properties",
             "expiryError", "authError", "timeOutError", "errorPath", "maxRefreshTryCount", "tokenResponsePath",
             "tokenType", "accessToken", "authHeaderName", "refreshType", "refreshTokenResponsePath",
             "refreshToken", "refreshTokenAuthError", "refrshTokenAuthError", "refreshTokenErrorPath",
             "refreshTokenCall", "maskInLogs", "maskTillLogs", "retryAfterCalls", "retryWaitSeconds",
             "apiRateLimitConfig", "cleanUpTextContent", "retryFailureStatusCode", "keyFile", "keyFilePassword",
             "keyManagerAlgorithm", "keyStoreType", "sslAlgorithmName", "ssl", "jwtConfig", "signedAlgorithm",
             "key", "jwtExpiryDuration", "username", "password", "client_id", "client_secret", "scope",
             "hmacType", "cookies", "testConnectionParams", "testname", "httpHeadersName", "httpParamsName"]

IMPORT_ROOT_KEYS = ["accountParams", "entitlementParams", "acctEntParams", "entOwnerParams", "entMappingParams",
                    "globalSettings", "showLogs", "sortDataByConfig"]
PARAMS_KEYS = ["connection", "processingType", "successResponses", "unsuccessResponses", "doNotChangeIfFailed",
               "call", "entTypes", "statusAndThresholdConfig", "createUsers", "adminName", "acctEntMappings",
               "globalSettings", "includeExistingInActiveAccounts", "statusColumn"]
IMPORT_CALL_KEYS = ["callOrder", "stageNumber", "connection", "http", "listField", "keyField", "colsToPropsMap",
                    "statusConfig", "pagination", "inputParams", "nextApiKeyField", "disableDeletedAccounts",
                    "disableDeletedEntitlements", "makeProcessingStatus", "processingType", "showJobHistory",
                    "acctIdPath", "entIdPath", "ownerIdPath", "acctKeyField", "entKeyField", "ownerKeyField",
                    "ent1IdPath", "ent2IdPath", "ent1KeyField", "ent2KeyField", "targetEntType", "mappingTypes",
                    "entListField", "addDependentTask", "removeDependentEntTask", "successResponses",
                    "unsuccessResponses", "entTypeLabels"]
HTTP_KEYS = ["url", "httpMethod", "httpHeaders", "httpParams", "httpContentType", "ssl"]
ENT_TYPE_KEYS = ["entTypeOrder", "entTypeLabels", "call", "acctEntMappings", "entOwnerMappings"]
THRESHOLD_KEYS = ["statusColumn", "activeStatus", "accountThresholdValue", "entThresholdValue",
                  "inactivateAccountsNotInFile", "inactivateEntsNotInFeed", "correlateInactiveAccounts",
                  "deleteLinks", "deleteAccEntForActiveAccounts", "accountsNotInImportAction"]
THRESHOLD_BOOLS = ["inactivateAccountsNotInFile", "inactivateEntsNotInFeed", "correlateInactiveAccounts",
                   "deleteLinks", "deleteAccEntForActiveAccounts"]
PROV_CALL_KEYS = ["name", "connection", "url", "httpMethod", "httpParams", "httpHeaders", "httpContentType",
                  "successResponses", "unsuccessResponses", "showResponse", "callCondition", "callListPath",
                  "callOrder", "ticketidPath", "ticketIdPath", "ticketStatusPath", "ticketStatusValue",
                  "disContinueStatusValue", "extraInfo", "colsToPropsMap", "userResponsePath", "keyField", "ssl"]
PROV_ROOT_KEYS = ["call", "accountIdPath", "dateFormat", "responseColsToPropsMap", "actions", "ticketIdPath",
                  "ticketidPath", "ticketStatusPath", "ticketStatusValue", "extraInfo"]
USER_IMPORT_KEYS = ["connection", "successResponses", "unsuccessResponses", "url", "httpMethod", "httpHeaders",
                    "httpParams", "httpContentType", "userResponsePath", "colsToPropsMap", "statusConfig",
                    "pagination", "errorCode", "errorCodePath", "type", "call", "keyField", "name", "listField"]


def _cp(prefix, n):
    return ["%s%d" % (prefix, i) for i in range(1, n + 1)]


BIND_ATTRS = {
    "user": ["username", "firstname", "preferedFirstName", "lastname", "middlename", "street", "city", "comments",
             "statuskey", "startdate", "enddate", "manager", "password", "location", "jobCode", "jobDescription",
             "employeeType", "systemUserName", "departmentNumber", "title", "state", "companyname", "costcenter",
             "departmentname", "employeeclass", "entity", "jobcodedesc", "locationdesc", "locationnumber", "siteid",
             "orgunitid", "region", "regioncode", "owner", "employeeid", "lastsyncdate", "createdate", "email",
             "phonenumber", "job_function", "country", "displayname", "locale", "secondaryPhone", "secondaryEmail",
             "leaveStatus", "riskscore", "userSource", "userSourceKey", "jobID", "savUpdateDate", "id", "userkey"]
            + _cp("customproperty", 65),
    "account": ["name", "updatedate", "updateUser", "systemid", "accountID", "saviyntConnectJobId", "displayName",
                "Accounts", "referenced_accountkey", "referenced_accountName", "description", "comments",
                "accounttype", "accountclass", "usergroup", "validfrom", "validthrough", "userlock",
                "incorrectlogons", "creator", "createdon", "lastlogondate", "lastpasswordchange", "passwordlockdate",
                "jobid", "privileged", "passwordchangestatus", "status", "accountkey", "id"]
               + _cp("customproperty", 65),
    "arsTasks": ["tasktype", "taskdate", "status", "password", "ownerType", "ownerkey", "comments", "accountName",
                 "upadteuser", "requestedBy", "users", "ArsTasks", "parenttask", "provisioningMetadata",
                 "provisioningComments", "startDate", "endDate", "Roles", "assignedFromRole", "assignedFromRule",
                 "assignedFromRoles", "ticketId", "source", "sourceId", "provisioningTries", "savconattrs", "id",
                 "ArsTasksDomainProperties", "taskkey"],
    "endpoints": ["endpointname", "description", "accountNameRule", "entsWithNewAccount", "ownerType", "ownerkey",
                  "requestowner", "requestownertype", "accessquery", "accountTypeNoDeprovision",
                  "accountTypeNoPasswordChange", "userAccountCorrelationRule", "accountTypeForServiceAccount",
                  "primaryAccountType", "createEntTaskforRemoveAcc", "allowRemoveAllRoleOnRequest",
                  "serviceAccountNameRule", "serviceAccountAccessQuery", "transients", "parentAccountPattern",
                  "displayName", "status", "roleTypeAsJson", "applicationLogo", "applicationUrl",
                  "disableaccountrequest", "enableCopyAccess", "lastImport", "createDate", "updateDate", "createdBy",
                  "updatedBy", "createdFrom", "accountNameValidatorRegex", "jrmDataPopulated", "taskemailtemplates"]
                 + _cp("customproperty", 65) + ["customproperty%dLabel" % i for i in range(1, 66)],
    "entitlementValue": ["entitlement_value", "description", "displayname", "entitlementID", "program",
                         "entitlementMappingJson", "entitlement_glossary", "status", "updateuser", "risk",
                         "soxcritical", "syscritical", "createdate", "updatedate", "orphan", "level", "priviliged",
                         "confidentiality", "ent_objHash", "roletype", "module", "access", "schemaname", "entclass",
                         "lastScanDate", "jobID", "saviyntConnectJobId", "saviyntConnectUpdateDate",
                         "acctEntMappingInfoColumnFromEnt", "priority", "entitlementtype", "entitlement_valuekey",
                         "id"] + _cp("customproperty", 65),
    "account_entitlements": ["entitlement_valuekey", "accountkey", "updatedate", "updateuser", "startdate",
                             "enddate", "lastusedenddate", "access", "arsTask", "assignedfromchild",
                             "assignedFromCompRole", "assignedFromRole", "assignedFromRule", "assignedFromRoles",
                             "jobId", "jrmRules", "lastCertifiedCampaignName", "lastCertifiedCampaignDate",
                             "lastCertifiedUser", "saviyntConnectJobId", "saviyntConnectUpdateDate", "uuid"],
}
BIND_ATTRS["task"] = BIND_ATTRS["arsTasks"]

ACCOUNT_COLS = ["accountID", "name", "displayName", "displayname", "status", "description", "comments",
                "accounttype", "accountclass", "usergroup", "validfrom", "validthrough", "userlock",
                "incorrectlogons", "creator", "createdon", "lastlogondate", "LASTLOGONDATE", "lastpasswordchange",
                "passwordlockdate", "privileged", "passwordchangestatus", "updatedate", "systemid",
                "accountkey"] + _cp("customproperty", 65)
ENT_COLS = ["entitlementID", "entitlement_value", "displayname", "displayName", "description", "status",
            "risk", "soxcritical", "syscritical", "priviliged", "confidentiality", "module", "access", "entclass",
            "acctEntMappingInfoColumnFromEnt", "entitlement_glossary", "level", "roletype", "priority",
            "orphan", "program"] + _cp("customproperty", 65)
USER_COLS = BIND_ATTRS["user"]


# --------------------------------------------------------------------------------------
# Findings
# --------------------------------------------------------------------------------------

class Report:
    SEV_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}

    def __init__(self):
        self.items = []

    def add(self, sev, path, msg, hint=None):
        self.items.append({"severity": sev, "path": path, "message": msg, "hint": hint})

    def error(self, path, msg, hint=None):
        self.add("ERROR", path, msg, hint)

    def warn(self, path, msg, hint=None):
        self.add("WARN", path, msg, hint)

    def info(self, path, msg, hint=None):
        self.add("INFO", path, msg, hint)

    def count(self, sev):
        return sum(1 for i in self.items if i["severity"] == sev)


def jp(path, key):
    if isinstance(key, int):
        return "%s[%d]" % (path, key)
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
        return "%s.%s" % (path, key)
    return "%s[%s]" % (path, json.dumps(key))


def suggest(word, options):
    m = difflib.get_close_matches(word, options, n=1, cutoff=0.75)
    if m:
        return m[0]
    low = {o.lower(): o for o in options}
    return low.get(word.lower())


def check_unknown_keys(rep, obj, path, known, what):
    for k in obj:
        if k in known:
            continue
        s = suggest(k, known)
        if s and s != k:
            rep.warn(jp(path, k), "Unknown %s attribute '%s' - did you mean '%s'?" % (what, k, s),
                     "Saviynt silently ignores misspelled attributes.")
        else:
            rep.info(jp(path, k), "'%s' is not a documented %s attribute." % (k, what))


# --------------------------------------------------------------------------------------
# Lenient parsing & repair
# --------------------------------------------------------------------------------------

class DupDict(dict):
    pass


def _pairs_hook(pairs):
    d = DupDict()
    dups = []
    for k, v in pairs:
        if k in d:
            dups.append(k)
        d[k] = v
    if dups:
        d.__dict__["_dups"] = dups
    return d


def repair_text(text):
    """String-aware cleanup of common copy/paste damage. Returns (text, [repairs])."""
    repairs = []
    if text.startswith("﻿"):
        text = text[1:]
        repairs.append("removed byte-order mark")
    if "“" in text or "”" in text:
        text = text.replace("“", '"').replace("”", '"')
        repairs.append("replaced curly double quotes “ ” with straight quotes")
    out = []
    i, n = 0, len(text)
    in_str = False
    counts = {"nbsp": 0, "zw": 0, "comment": 0, "comma": 0, "ctrl": 0}
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                out.append(text[i:i + 2])
                i += 2
                continue
            if c == '"':
                in_str = False
                out.append(c)
            elif c in "\n\r\t":
                out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[c])
                counts["ctrl"] += 1
            else:
                out.append(c)
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c in "   ":
            out.append(" ")
            counts["nbsp"] += 1
            i += 1
        elif c in "​‌‍⁠﻿":
            counts["zw"] += 1
            i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            counts["comment"] += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            counts["comment"] += 1
        elif c == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n ":
                j += 1
            if j < n and text[j] in "}]":
                counts["comma"] += 1
                i += 1
            else:
                out.append(c)
                i += 1
        else:
            out.append(c)
            i += 1
    labels = {"nbsp": "replaced %d non-breaking space(s)", "zw": "removed %d zero-width character(s)",
              "comment": "removed %d comment(s)", "comma": "removed %d trailing comma(s)",
              "ctrl": "escaped %d raw newline/tab character(s) inside strings"}
    for k, v in counts.items():
        if v:
            repairs.append(labels[k] % v)
    return "".join(out), repairs


def parse_error_context(text, err):
    lines = text.splitlines() or [""]
    ln = max(1, min(err.lineno, len(lines)))
    line = lines[ln - 1]
    col = err.colno
    start = max(0, col - 60)
    snippet = line[start:col + 40]
    caret = " " * (col - 1 - start) + "^"
    hint = None
    m = err.msg
    before = line[:col - 1]
    if "Expecting ',' delimiter" in m and re.search(r'"[^"]*$', before) and "\\" not in before[-3:]:
        hint = ('An unescaped double quote probably ends a string early. Inside string values such as '
                'httpParams every inner quote must be written as \\".')
    elif "Expecting property name enclosed in double quotes" in m:
        hint = ("Keys must be in double quotes; this is also what trailing commas, comments, single quotes or "
                "non-breaking spaces (from copying web pages) look like. Try --repair.")
    elif "Invalid control character" in m:
        hint = "A raw line break or tab is inside a string. Use \\n / \\t, or try --repair."
    elif "Extra data" in m:
        hint = ("There is content after the top-level value. A snippet like  \"pagination\": {...}  must be "
                "wrapped in { } to be a JSON document.")
    elif "Invalid \\escape" in m:
        hint = "Backslashes inside strings must be doubled (\\\\)."
    return "line %d, column %d: %s\n    %s\n    %s" % (ln, col, m, snippet, caret), hint


def load_json(text, repair=False):
    """Returns (obj, report_items, error_text). obj None on failure."""
    notes = []
    attempts = [(text, [])]
    if repair:
        fixed, reps = repair_text(text)
        attempts = [(fixed, reps)]
    last_err = None
    for t, reps in attempts:
        try:
            obj = json.loads(t, object_pairs_hook=_pairs_hook)
            for r in reps:
                notes.append(("INFO", "$", "Repaired: " + r))
            if isinstance(obj, str):
                try:
                    inner = json.loads(obj, object_pairs_hook=_pairs_hook)
                    if isinstance(inner, (dict, list)):
                        notes.append(("INFO", "$", "Input was a JSON-encoded string; decoded it once."))
                        obj = inner
                except ValueError:
                    pass
            return obj, notes, None
        except json.JSONDecodeError as e:
            last_err = (t, e)
    t, e = last_err
    if e.msg == "Extra data" and t.lstrip().startswith('"'):
        try:
            obj = json.loads("{" + t.strip().rstrip(",") + "}", object_pairs_hook=_pairs_hook)
            notes.append(("INFO", "$", "Input is a fragment (\"key\": value); wrapped it in { } to validate."))
            return obj, notes, None
        except ValueError:
            pass
    ctx, hint = parse_error_context(t, e)
    if not repair:
        fixed, reps = repair_text(text)
        if reps:
            try:
                json.loads(fixed)
                hint = (hint + " " if hint else "") + "Running with --repair fixes it (%s)." % "; ".join(reps)
            except ValueError:
                pass
    return None, notes, (ctx, hint)


def report_dups(rep, obj, path="$"):
    if isinstance(obj, dict):
        for k in obj.__dict__.get("_dups", []) if isinstance(obj, DupDict) else []:
            rep.error(jp(path, k), "Duplicate key '%s' - only the last value is kept." % k)
        for k, v in obj.items():
            report_dups(rep, v, jp(path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            report_dups(rep, v, jp(path, i))


# --------------------------------------------------------------------------------------
# Binding-expression helpers  ( ${ ... } )
# --------------------------------------------------------------------------------------

def find_expressions(s):
    """Yield (start, end_exclusive, inner) for every ${...}; end=None if unterminated."""
    i, n = 0, len(s)
    while True:
        i = s.find("${", i)
        if i < 0:
            return
        j, depth, q = i + 2, 1, None
        while j < n:
            c = s[j]
            if q:
                if c == "\\":
                    j += 2
                    continue
                if c == q:
                    q = None
            elif c in "'\"":
                q = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            # retry ignoring quotes (expressions can contain lone quotes in odd configs)
            k, depth = i + 2, 1
            while k < n:
                if s[k] == "{":
                    depth += 1
                elif s[k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            if k >= n:
                yield (i, None, s[i + 2:])
                return
            j = k
        yield (i, j + 1, s[i + 2:j])
        i = j + 1


def _strip_literals(expr):
    return re.sub(r"'(?:\\.|[^'\\])*'", "''", expr)


ATTR_RE = re.compile(r"(?<![\w.$])(user|account|arsTasks|task|endpoints|entitlementValue|account_entitlements)"
                     r"\s*(?:\?\.|\.)\s*([A-Za-z_]\w*)(\s*\()?")
RESP_RE = re.compile(r"(?<![\w.])response\s*(?:\?\.|\.)\s*([A-Za-z_]\w*)")


def check_bindings(rep, s, path, ctx):
    """ctx: dict(kind='provisioning'|'import'|'connection'|'ticket', calls=[names before this one], all_calls=[...])"""
    if not isinstance(s, str) or "${" not in s:
        return
    for start, end, inner in find_expressions(s):
        if end is None:
            rep.error(path, "Unterminated binding expression starting at '%s'." % s[start:start + 40],
                      "Every ${ needs a matching }.")
            continue
        if not inner.strip():
            rep.error(path, "Empty binding expression ${}.")
            continue
        if ctx.get("kind") not in ("provisioning", "ticket"):
            continue
        clean = _strip_literals(inner)
        for m in ATTR_RE.finditer(clean):
            root, attr, call = m.group(1), m.group(2), m.group(3)
            if call:
                continue  # method on the root object, e.g. account.get(...)
            if attr in ("get", "toString", "equals", "contains", "size", "containsKey", "keySet"):
                continue
            known = BIND_ATTRS[root]
            if attr not in known:
                s2 = suggest(attr, known)
                if s2:
                    rep.warn(path, "Binding '%s.%s' - attribute names are case-sensitive; did you mean '%s.%s'?"
                             % (root, attr, root, s2))
                else:
                    rep.info(path, "Binding '%s.%s' is not in the handbook's attribute list for '%s'."
                             % (root, attr, root))
        calls = ctx.get("calls")
        if calls is not None:
            for m in RESP_RE.finditer(clean):
                ref = m.group(1)
                if ref in ("completeResponseMap", "objectList", "message", "statusCode", "headers", "get",
                           "containsKey", "keySet", "size", "toString", "each", "find", "findAll", "collect"):
                    continue
                if not _call_ref_ok(ref, calls):
                    later = _call_ref_ok(ref, ctx.get("all_calls", []))
                    if later:
                        rep.error(path, "'response.%s' refers to a call that runs later - responses are only "
                                        "available from earlier calls." % ref)
                    else:
                        rep.warn(path, "'response.%s' does not match any earlier call name (%s)."
                                 % (ref, ", ".join(calls) or "none"))


def _call_ref_ok(ref, names):
    for nm in names:
        if ref == nm:
            return True
        if ref.startswith(nm) and ref[len(nm):].isdigit():
            return True  # same-name calls are suffixed 1,2,...
    return False


def body_json_check(rep, s, path, content_type):
    """Validate a JSON body held in a string (httpParams) after neutralising ${...} expressions."""
    if not isinstance(s, str):
        return
    st = s.strip()
    if not st:
        return
    exprs = list(find_expressions(s))
    if exprs and exprs[0][0] == s.index(st[0]) and exprs[0][1] is not None and exprs[0][1] >= len(s.rstrip()):
        return  # whole body is one dynamic expression
    if st[0] not in "{[":
        if content_type and "json" in content_type.lower():
            rep.warn(path, "httpContentType is JSON but httpParams does not start with { or [.")
        return
    # build substituted text with an index map back to the original
    out, idx = [], []
    i, n, in_str = 0, len(s), False
    expr_at = {a: b for a, b, _ in exprs if b is not None}
    while i < n:
        if i in expr_at:
            rep_txt = "X" if in_str else "0"
            out.append(rep_txt)
            idx.append(i)
            i = expr_at[i]
            continue
        c = s[i]
        if in_str and c == "\\" and i + 1 < n:
            out.append(s[i:i + 2])
            idx.extend([i, i + 1])
            i += 2
            continue
        if c == '"':
            in_str = not in_str
        out.append(c)
        idx.append(i)
        i += 1
    sub = "".join(out)
    try:
        json.loads(sub)
    except json.JSONDecodeError as e:
        p = idx[min(e.pos, len(idx) - 1)] if idx else 0
        snippet = s[max(0, p - 50):p + 30]
        rep.warn(path, "httpParams body is not valid JSON (%s at char %d): ...%s..." % (e.msg, p, snippet),
                 "The target receives this text as-is. Check quotes/braces; decode it with "
                 "`format --unpack-params` to see the structure.")


# --------------------------------------------------------------------------------------
# Shared checks
# --------------------------------------------------------------------------------------

PLACEHOLDER_RE = re.compile(r"<<?[A-Za-z][^<>]{0,40}>>?|@@?[A-Z_]+@@?|(?<!\$)\{(?:org|url|domain|tenant)[^{}]*\}")


def check_placeholders(rep, obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            check_placeholders(rep, v, jp(path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_placeholders(rep, v, jp(path, i))
    elif isinstance(obj, str):
        m = PLACEHOLDER_RE.search(obj)
        if m:
            rep.info(path, "Template placeholder '%s' still present - replace before pasting into EIC." % m.group(0))


def check_method(rep, v, path, required=True):
    if v is None:
        if required:
            rep.error(path, "httpMethod is required.", "One of: " + ", ".join(HTTP_METHODS))
        return
    if not isinstance(v, str):
        rep.error(path, "httpMethod must be a string.")
        return
    if "${" in v:
        return
    if v not in HTTP_METHODS:
        if v.upper() in HTTP_METHODS:
            rep.warn(path, "httpMethod '%s' should be upper-case: '%s'." % (v, v.upper()))
        else:
            rep.error(path, "Unsupported httpMethod '%s'." % v, "Use one of: " + ", ".join(HTTP_METHODS))


def check_url(rep, v, path, required=True, allow_empty=False):
    if v is None:
        if required:
            rep.error(path, "url is required.")
        return
    if not isinstance(v, str):
        rep.error(path, "url must be a string.")
        return
    if v == "":
        if not allow_empty:
            rep.warn(path, "url is empty.")
        return
    if v.startswith("${"):
        return
    if re.match(r"^https?:/[^/]", v):
        rep.error(path, "Malformed URL scheme: '%s' (needs '://')." % v[:30])
    elif not re.match(r"^(https?://|<|@|\{|\$)", v, re.I):
        rep.warn(path, "url '%s' does not start with http:// or https://." % v[:40])
    no_expr = v
    for a, b, _ in reversed(list(find_expressions(v))):
        if b:
            no_expr = no_expr[:a] + "X" + no_expr[b:]
    no_expr = PLACEHOLDER_RE.sub("X", no_expr)
    if re.search(r"\s", no_expr):
        rep.warn(path, "url contains whitespace outside binding expressions: '%s'." % v[:80],
                 "Spaces must be URL-encoded as %20.")
    body = re.sub(r"^<?https?://", "", no_expr)
    if "//" in body.split("?")[0]:
        rep.warn(path, "url path contains '//' - usually an accidental double slash.")


def check_headers(rep, h, path, kind):
    if h is None:
        return
    if not isinstance(h, dict):
        rep.error(path, "httpHeaders must be an object.")
        return
    for k, v in h.items():
        p = jp(path, k)
        if not isinstance(v, (str, int, float, bool)):
            rep.warn(p, "Header value should be a string.")
            continue
        if kind != "connection" and k.lower() == "authorization" and isinstance(v, str) and "${" not in v:
            if re.match(r"(?i)^\s*(bearer|basic)\s+\S{12,}", v) or len(v) > 40:
                rep.warn(p, "Hard-coded credential in Authorization header.",
                         "Use \"${access_token}\" so the token comes from ConnectionJSON (and is refreshed/masked).")


def check_content_type(rep, v, path):
    if v is None or not isinstance(v, str) or "${" in v:
        return
    if re.search(r"\s/|/\s", v):
        rep.warn(path, "httpContentType '%s' contains a space around '/'." % v)
    elif v and not re.match(r"^[\w.+-]+/[\w.+-]+(\s*;.*)?$", v):
        rep.warn(path, "httpContentType '%s' does not look like a MIME type." % v)


def check_status_codes(rep, codes, path):
    if not isinstance(codes, list):
        rep.error(path, "statusCode must be a list of integers.")
        return
    for i, c in enumerate(codes):
        p = jp(path, i)
        if c is None:
            continue
        if isinstance(c, str) and c.isdigit():
            rep.warn(p, "Status code \"%s\" should be a number, not a string." % c)
            c = int(c)
        if not isinstance(c, int) or isinstance(c, bool):
            rep.error(p, "Status code must be an integer.")
        elif not 100 <= c <= 599:
            rep.warn(p, "%d is not a valid HTTP status code." % c, "Typo? (e.g. 2014 instead of 204)")


def check_responses(rep, v, path):
    if v is None:
        return
    if isinstance(v, dict):
        if "statusCode" in v:
            check_status_codes(rep, v["statusCode"], jp(path, "statusCode"))
    elif isinstance(v, list):
        for i, item in enumerate(v):
            if not isinstance(item, dict):
                rep.error(jp(path, i), "Each response matcher must be an object, e.g. {\"message\": \"...\"}.")
    else:
        rep.error(path, "Must be an object (e.g. {\"statusCode\":[200]}) or a list of {\"message\": ...}.")


MAP_RE = re.compile(r"^(.*)~#~([A-Za-z]+)$", re.S)


def check_mapping(rep, m, path, known_cols, what):
    if m is None:
        return
    if not isinstance(m, dict):
        rep.error(path, "%s must be an object of column -> \"<sourcePath>~#~<dataType>\"." % what)
        return
    lower_known = {c.lower() for c in known_cols}
    for col, val in m.items():
        p = jp(path, col)
        if known_cols and col.lower() not in lower_known:
            s = suggest(col, known_cols)
            if s:
                rep.warn(p, "Column '%s' is not a known IGA column - did you mean '%s'?" % (col, s))
            else:
                rep.info(p, "Column '%s' is not a standard IGA column." % col)
        if not isinstance(val, str):
            rep.error(p, "Mapping value must be a string like \"id~#~char\".")
            continue
        mm = MAP_RE.match(val)
        if not mm:
            hint = None
            if re.search(r"#(char|date|bool|json)$", val):
                hint = "Separator must be '~#~', e.g. \"%s\"." % re.sub(r"~?#~?(\w+)$", r"~#~\1", val)
            else:
                hint = "Add a data type, e.g. \"%s~#~char\"." % val
            rep.error(p, "Mapping '%s' is not in the form <sourcePath>~#~<dataType>." % val, hint)
            continue
        src, dt = mm.group(1), mm.group(2)
        if dt not in DATA_TYPES:
            s = suggest(dt, DATA_TYPES)
            if s and s.lower() == dt.lower():
                rep.warn(p, "Data type '%s' should be written '%s'." % (dt, s))
            else:
                rep.error(p, "Unknown data type '%s'." % dt, "Supported: " + ", ".join(DATA_TYPES))
        if not src:
            rep.error(p, "Source path before '~#~' is empty.")
        if src.count("[") != src.count("]"):
            rep.error(p, "Unbalanced [ ] in source path '%s'." % src)


def check_pagination(rep, pg, path):
    if pg is None:
        return
    if not isinstance(pg, dict):
        rep.error(path, "pagination must be an object.")
        return
    kinds = [k for k in ("nextUrl", "page", "offset", "PageWithHttpParamsAndHeaders") if k in pg]
    if not kinds:
        rep.error(path, "pagination needs one of: nextUrl, page, offset.")
    elif len(kinds) > 1:
        rep.warn(path, "pagination defines more than one style (%s); use one." % ", ".join(kinds))
    check_unknown_keys(rep, pg, path, ["nextUrl", "page", "offset", "PageWithHttpParamsAndHeaders"], "pagination")
    if isinstance(pg.get("nextUrl"), dict):
        nu = pg["nextUrl"]
        p = jp(path, "nextUrl")
        np_ = nu.get("nextUrlPath")
        if not isinstance(np_, str) or not np_:
            rep.error(jp(p, "nextUrlPath"), "nextUrlPath is required (a ${...} expression).")
        else:
            check_bindings(rep, np_, jp(p, "nextUrlPath"), {"kind": "import"})
            if "${" not in np_:
                rep.warn(jp(p, "nextUrlPath"), "nextUrlPath should be a ${...} expression that returns null on "
                                               "the last page.")
            elif re.search(r"\bresponse\b", np_) and not re.search(r"completeResponseMap|objectList", np_):
                rep.warn(jp(p, "nextUrlPath"), "Reference the body via response.completeResponseMap.<path>.")
            elif "null" not in np_ and "?" not in np_:
                rep.info(jp(p, "nextUrlPath"), "Consider a ternary that returns null when there is no next "
                                               "page, otherwise pagination may not stop.")
    if isinstance(pg.get("page"), dict):
        pp = pg["page"]
        p = jp(path, "page")
        check_unknown_keys(rep, pp, p, ["pageSizeParam", "pageSize", "pageRecordCount", "pageNumberParam",
                                        "totalCountPath", "firstPageNumber"], "page-pagination")
        for k in ("pageSizeParam", "pageSize", "pageNumberParam"):
            if k not in pp:
                rep.error(jp(p, k), "'%s' is required for page pagination." % k)
        if "pageSize" in pp and not isinstance(pp["pageSize"], int):
            rep.warn(jp(p, "pageSize"), "pageSize should be an integer.")
        if "firstPageNumber" in pp and pp["firstPageNumber"] not in (0, 1):
            rep.warn(jp(p, "firstPageNumber"), "firstPageNumber is normally 0 or 1.")
        for k in ("totalCountPath", "pageRecordCount"):
            v = pp.get(k)
            if isinstance(v, str) and v and not v.isdigit() and not v.startswith(("completeResponseMap", "headers")):
                rep.warn(jp(p, k), "'%s' should start with completeResponseMap. (body) or headers. (header)." % k)
    if isinstance(pg.get("offset"), dict):
        op = pg["offset"]
        p = jp(path, "offset")
        check_unknown_keys(rep, op, p, ["offsetParam", "startOffsetIndex", "batchParam", "batchSize", "url",
                                        "paramOrder", "paramPosition", "totalCountPath"], "offset-pagination")
        for k in ("offsetParam", "batchParam", "batchSize", "totalCountPath"):
            if k not in op:
                rep.error(jp(p, k), "'%s' is required for offset pagination." % k)
        if "batchSize" in op and not isinstance(op["batchSize"], int):
            rep.warn(jp(p, "batchSize"), "batchSize should be an integer.")
        if isinstance(op.get("paramPosition"), str):
            for part in [x.strip() for x in op["paramPosition"].split(",")]:
                if part not in ("url", "httpHeaders", "httpParams"):
                    rep.error(jp(p, "paramPosition"), "Invalid paramPosition '%s' (url, httpHeaders, httpParams)."
                              % part)


def check_threshold(rep, cfg, path, mapped_cols=None):
    if cfg is None:
        return
    if not isinstance(cfg, dict):
        rep.error(path, "statusAndThresholdConfig must be an object.")
        return
    check_unknown_keys(rep, cfg, path, THRESHOLD_KEYS, "statusAndThresholdConfig")
    for k in THRESHOLD_BOOLS:
        if k in cfg and not isinstance(cfg[k], bool):
            rep.warn(jp(path, k), "'%s' must be true/false (JSON boolean). Invalid values fall back to the "
                                  "default (false)." % k)
    if "accountThresholdValue" in cfg:
        v = cfg["accountThresholdValue"]
        p = jp(path, "accountThresholdValue")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            rep.warn(p, "accountThresholdValue must be an integer; the connector will use the default (1000).")
        elif isinstance(v, float):
            rep.warn(p, "Decimal accountThresholdValue is ignored; the default (1000) is used.")
        elif v <= 0:
            rep.warn(p, "accountThresholdValue must be > 0; the default (1000) is used.")
        elif v > 5000:
            rep.info(p, "High threshold (%d). Saviynt recommends a low value (e.g. 50 or your daily average "
                        "terminations) to guard against mass inactivation." % v)
    if "activeStatus" in cfg:
        a = cfg["activeStatus"]
        p = jp(path, "activeStatus")
        if not isinstance(a, list):
            rep.error(p, "activeStatus must be a list of strings.")
        else:
            for i, x in enumerate(a):
                if not isinstance(x, str):
                    rep.warn(jp(p, i), "activeStatus values should be strings (\"%s\")." % x)
            if not a:
                rep.info(p, "Empty activeStatus: every imported account is treated as active.")
    sc = cfg.get("statusColumn")
    if sc is not None:
        if not isinstance(sc, str) or not sc:
            rep.error(jp(path, "statusColumn"), "statusColumn must be an account column name.")
        elif mapped_cols is not None and sc.lower() not in {c.lower() for c in mapped_cols}:
            rep.warn(jp(path, "statusColumn"), "statusColumn '%s' is not mapped in any account call's "
                                               "colsToPropsMap." % sc)
        if "activeStatus" not in cfg:
            rep.info(path, "statusColumn set without activeStatus: all imported accounts will be active.")
    et = cfg.get("entThresholdValue")
    if et is not None:
        p = jp(path, "entThresholdValue")
        types_ = et.get("entType") if isinstance(et, dict) else None
        if not isinstance(types_, dict):
            rep.error(p, "entThresholdValue must look like {\"entType\": {\"Group\": {\"ent\": 100}}}.")
        else:
            for t, v in types_.items():
                if not isinstance(v, dict) or not isinstance(v.get("ent"), int) or isinstance(v.get("ent"), bool):
                    rep.error(jp(jp(p, "entType"), t), "Expected {\"ent\": <integer>}.")


def check_conn_ref(rep, name, path, ctx):
    if name is None:
        return
    if not isinstance(name, str) or not name:
        rep.error(path, "connection must be the name of an authentication in ConnectionJSON.")
        return
    known = ctx.get("connections")
    if known is not None and name not in known:
        s = suggest(name, list(known))
        rep.error(path, "connection '%s' is not defined in ConnectionJSON (%s)." % (name, ", ".join(known) or "none"),
                  ("Did you mean '%s'?" % s) if s else None)
    ctx.setdefault("used_connections", set()).add(name)


# --------------------------------------------------------------------------------------
# Type detection
# --------------------------------------------------------------------------------------

def detect_type(obj):
    if not isinstance(obj, dict):
        return None
    keys = set(obj)
    if "authentications" in keys:
        return "ConnectionJSON"
    if keys & {"accountParams", "entitlementParams", "acctEntParams", "entOwnerParams", "entMappingParams"}:
        return "ImportAccountEntJSON"
    if keys and keys <= set(FRAGMENT_KEYS):
        return "Fragment"
    if keys == {"statusAndThresholdConfig"} or (keys & set(THRESHOLD_KEYS) and not keys & {"call", "url"}):
        return "StatusThresholdConfig"
    if "actions" in keys:
        return "UpdateUserJSON"
    if "accountIdPath" in keys:
        return "CreateAccountJSON"
    if "userResponsePath" in keys or obj.get("type") == "multiCall" or ("url" in keys and "colsToPropsMap" in keys):
        return "ImportUserJSON"
    calls = obj.get("call")
    flat = [c for c in calls if isinstance(c, dict)] if isinstance(calls, list) else []
    if keys & {"ticketStatusPath", "ticketStatusValue"} or any(
            c.keys() & {"ticketStatusPath", "ticketStatusValue"} for c in flat):
        return "TicketStatusJSON"
    if keys & {"ticketIdPath", "ticketidPath"} or any(c.keys() & {"ticketIdPath", "ticketidPath"} for c in flat):
        return "CreateTicketJSON"
    if isinstance(calls, list):
        return "ProvisioningJSON"
    return None


# --------------------------------------------------------------------------------------
# Validators
# --------------------------------------------------------------------------------------

def v_connection(rep, obj, ctx):
    if not isinstance(obj, dict) or "authentications" not in obj:
        rep.error("$", "ConnectionJSON must be an object with an 'authentications' block.")
        return
    check_unknown_keys(rep, obj, "$", ["authentications"], "ConnectionJSON root")
    auths = obj["authentications"]
    if not isinstance(auths, dict) or not auths:
        rep.error("$.authentications", "authentications must be a non-empty object of named auth blocks.")
        return
    for name, a in auths.items():
        p = jp("$.authentications", name)
        if not isinstance(a, dict):
            rep.error(p, "Authentication '%s' must be an object." % name)
            continue
        check_unknown_keys(rep, a, p, AUTH_KEYS, "ConnectionJSON")
        at_raw = a.get("authType")
        if not at_raw:
            rep.error(jp(p, "authType"), "authType is required.", "e.g. oauth2, Basic, BasicWithAccessToken, Jwt")
            continue
        at = AUTH_TYPES.get(str(at_raw).lower())
        if not at:
            rep.warn(jp(p, "authType"), "Unrecognised authType '%s'." % at_raw,
                     "Documented: " + ", ".join(AUTH_TYPES.values()))
        props = a.get("properties") if isinstance(a.get("properties"), dict) else {}
        plow = {k.lower(): k for k in props}

        def need(key, sev="ERROR", why=""):
            if key not in a or a.get(key) in (None,):
                rep.add(sev, jp(p, key), "'%s' is required for authType %s.%s" % (key, at_raw, why))

        def need_prop(*keys):
            for k in keys:
                if k.lower() not in plow:
                    rep.error(jp(jp(p, "properties"), k), "properties.%s is required for authType %s." % (k, at_raw))

        if at == "oauth2":
            for k in ("url", "httpMethod", "tokenResponsePath"):
                need(k)
            for k in ("httpParams", "httpHeaders", "httpContentType", "accessToken"):
                need(k, "WARN")
            if a.get("url") == "":
                rep.warn(jp(p, "url"), "oauth2 with empty url: the token can never be regenerated.")
        elif at == "Basic":
            if not ({"username", "password"} <= set(plow) or ({"username", "password"} <= set(a))):
                rep.error(jp(p, "properties"), "Basic auth needs properties.username (or userName) and "
                                               "properties.password.")
            if a.get("tokenType") not in (None, "Basic"):
                rep.warn(jp(p, "tokenType"), "tokenType should be 'Basic' for Basic authentication.")
        elif at == "BasicWithAccessToken":
            need("accessToken")
        elif at in ("BasicWithHmac", "HMAC"):
            need_prop("IKEY", "SKEY")
            if at == "HMAC" and str(a.get("hmacType", "")).lower() not in ("", "veracode"):
                rep.info(jp(p, "hmacType"), "Only hmacType 'veracode' is documented.")
        elif at == "cookies":
            need_prop("apiKey")
        elif at == "SignedHeaders":
            need_prop("userId", "keyFilePath")
        elif at == "Jwt":
            jc = a.get("jwtConfig")
            if not isinstance(jc, dict):
                rep.error(jp(p, "jwtConfig"), "jwtConfig (jwtHeader + jwtPayload) is required for Jwt.")
                jc = {}
            for k in ("jwtHeader", "jwtPayload"):
                if k not in jc:
                    rep.error(jp(jp(p, "jwtConfig"), k), "jwtConfig.%s is required." % k)
            for k in ("signedAlgorithm", "key", "jwtExpiryDuration"):
                if k not in a and k not in jc:
                    rep.error(jp(p, k), "'%s' is required for Jwt (in the auth block or jwtConfig)." % k)
            alg = a.get("signedAlgorithm", jc.get("signedAlgorithm"))
            if isinstance(alg, str) and not PLACEHOLDER_RE.search(alg) and not re.match(r"^(HS|RS|ES|PS)(256|384|512)$", alg):
                rep.warn(jp(p, "signedAlgorithm"), "signedAlgorithm '%s' - expected HMAC/RSA/ECDSA such as RS256."
                         % alg)

        check_url(rep, a.get("url"), jp(p, "url"), required=False, allow_empty=True)
        check_method(rep, a.get("httpMethod"), jp(p, "httpMethod"), required=False)
        check_headers(rep, a.get("httpHeaders"), jp(p, "httpHeaders"), "connection")
        check_content_type(rep, a.get("httpContentType"), jp(p, "httpContentType"))
        if "httpParams" in a and not isinstance(a["httpParams"], (dict, str)):
            rep.error(jp(p, "httpParams"), "httpParams must be an object (or string).")
        if "maxRefreshTryCount" in a and (not isinstance(a["maxRefreshTryCount"], int)
                                          or isinstance(a["maxRefreshTryCount"], bool)
                                          or a["maxRefreshTryCount"] < 1):
            rep.warn(jp(p, "maxRefreshTryCount"), "maxRefreshTryCount should be a positive integer.")
        for k in ("authError", "refreshTokenAuthError", "refrshTokenAuthError"):
            if k in a and not isinstance(a[k], list):
                rep.warn(jp(p, k), "%s should be a list of error strings." % k)
        if "retryFailureStatusCode" in a:
            check_status_codes(rep, a["retryFailureStatusCode"], jp(p, "retryFailureStatusCode"))
        tt = a.get("tokenType")
        if isinstance(tt, str) and tt not in ("Bearer", "Basic", ""):
            s = "Bearer" if tt.lower() == "bearer" else ("Basic" if tt.lower() == "basic" else None)
            if s:
                rep.warn(jp(p, "tokenType"), "tokenType should be '%s'." % s)
            else:
                rep.info(jp(p, "tokenType"), "Uncommon tokenType '%s' (usually Bearer, Basic or empty)." % tt)
        trp = a.get("tokenResponsePath")
        if isinstance(trp, str) and re.match(r"(?i)^#?headers#?", trp) and not trp.startswith("#HEADERS#"):
            rep.error(jp(p, "tokenResponsePath"), "Header token paths must start with '#HEADERS#' (upper-case).")
        if isinstance(trp, str) and trp.startswith("#HEADERS#") and "authHeaderName" not in a:
            rep.info(jp(p, "authHeaderName"), "Token comes from a response header; set authHeaderName if the "
                                              "target expects it in a header other than Authorization.")
        if "apiRateLimitConfig" in a:
            ar = a["apiRateLimitConfig"]
            if not isinstance(ar, dict):
                rep.error(jp(p, "apiRateLimitConfig"), "apiRateLimitConfig must be an object.")
            else:
                for k in ("retryAfterCalls", "retryWaitSeconds"):
                    if k in ar and not isinstance(ar[k], int):
                        rep.warn(jp(jp(p, "apiRateLimitConfig"), k), "%s should be an integer." % k)
        if "maskInLogs" in a and not isinstance(a["maskInLogs"], (list, str)):
            rep.warn(jp(p, "maskInLogs"), "maskInLogs should be a list (or comma-separated string).")
        rtc = a.get("refreshTokenCall")
        if rtc is not None:
            if not isinstance(rtc, dict):
                rep.error(jp(p, "refreshTokenCall"), "refreshTokenCall must be an object.")
            else:
                for k in ("url", "httpMethod"):
                    if k not in rtc:
                        rep.error(jp(jp(p, "refreshTokenCall"), k), "refreshTokenCall.%s is required." % k)
                check_url(rep, rtc.get("url"), jp(jp(p, "refreshTokenCall"), "url"), required=False)
                check_method(rep, rtc.get("httpMethod"), jp(jp(p, "refreshTokenCall"), "httpMethod"), False)
        tcp = a.get("testConnectionParams")
        if isinstance(tcp, dict):
            pt = jp(p, "testConnectionParams")
            h = tcp.get("http")
            if not isinstance(h, dict):
                rep.error(jp(pt, "http"), "testConnectionParams.http is required.")
            else:
                check_http(rep, h, jp(pt, "http"), {"kind": "import"})
            check_responses(rep, tcp.get("successResponses"), jp(pt, "successResponses"))
        # secrets hygiene
        for k in ("password", "client_secret", "SKEY", "key", "keyFilePassword"):
            for container, cp in ((a, p), (props, jp(p, "properties"))):
                v = container.get(k)
                if isinstance(v, str) and v and not PLACEHOLDER_RE.search(v) and "${" not in v and len(v) > 3:
                    rep.info(jp(cp, k), "Contains a literal secret - fine inside EIC (stored encrypted), but don't "
                                        "commit this file to git.")


def check_http(rep, h, path, ctx):
    check_unknown_keys(rep, h, path, HTTP_KEYS, "http")
    check_url(rep, h.get("url"), jp(path, "url"))
    check_method(rep, h.get("httpMethod"), jp(path, "httpMethod"))
    check_headers(rep, h.get("httpHeaders"), jp(path, "httpHeaders"), ctx.get("kind"))
    check_content_type(rep, h.get("httpContentType"), jp(path, "httpContentType"))
    for k in ("url", "httpParams"):
        check_bindings(rep, h.get(k), jp(path, k), ctx)
    if isinstance(h.get("httpParams"), str):
        body_json_check(rep, h["httpParams"], jp(path, "httpParams"), h.get("httpContentType"))


def check_import_call(rep, name, c, path, kind, ctx, params_conn, ent_type=None):
    if not isinstance(c, dict):
        rep.error(path, "Call '%s' must be an object." % name)
        return
    check_unknown_keys(rep, c, path, IMPORT_CALL_KEYS, "import call")
    for k in ("callOrder", "stageNumber"):
        if k not in c:
            rep.warn(jp(path, k), "'%s' is missing (use 0 for the first call)." % k)
        elif not isinstance(c[k], int) or isinstance(c[k], bool) or c[k] < 0:
            rep.error(jp(path, k), "'%s' must be a non-negative integer." % k)
    if "connection" in c:
        check_conn_ref(rep, c["connection"], jp(path, "connection"), ctx)
    elif not params_conn:
        rep.error(jp(path, "connection"), "No connection set on this call or its parent params block.")
    h = c.get("http")
    if not isinstance(h, dict):
        rep.error(jp(path, "http"), "http block (url, httpMethod, httpHeaders, httpContentType) is required.")
    else:
        check_http(rep, h, jp(path, "http"), {"kind": "import"})
    if kind in ("account", "entitlement"):
        if "listField" not in c:
            rep.warn(jp(path, "listField"), "listField is missing - use \"\" when objects are at the top level.")
        elif not isinstance(c["listField"], str):
            rep.error(jp(path, "listField"), "listField must be a string path.")
        cols = ACCOUNT_COLS if kind == "account" else ENT_COLS
        m = c.get("colsToPropsMap")
        if m is None:
            rep.error(jp(path, "colsToPropsMap"), "colsToPropsMap is required.")
        check_mapping(rep, m, jp(path, "colsToPropsMap"), cols, "colsToPropsMap")
        kf = c.get("keyField")
        if kf is None:
            rep.error(jp(path, "keyField"), "keyField is required (e.g. %s)."
                      % ("accountID" if kind == "account" else "entitlementID"))
        elif isinstance(m, dict) and m and kf not in m:
            rep.error(jp(path, "keyField"), "keyField '%s' is not mapped in colsToPropsMap." % kf,
                      "Map it, or set keyField to one of: " + ", ".join(list(m)[:6]))
        if isinstance(m, dict) and c.get("callOrder", 0) == 0:
            lm = {k.lower() for k in m}
            if kind == "account" and "name" not in lm:
                rep.warn(jp(path, "colsToPropsMap"), "First account call does not map 'name' (account name).")
            if kind == "entitlement" and "entitlement_value" not in lm:
                rep.warn(jp(path, "colsToPropsMap"), "First entitlement call does not map 'entitlement_value'.")
        sc = c.get("statusConfig")
        if sc is not None and (not isinstance(sc, dict) or not {"active", "inactive"} & set(sc)):
            rep.warn(jp(path, "statusConfig"), "statusConfig should look like {\"active\":\"true\",\"inactive\":"
                                               "\"false\"}.")
    else:
        if "colsToPropsMap" in c:
            check_mapping(rep, c["colsToPropsMap"], jp(path, "colsToPropsMap"), [], "colsToPropsMap")
    for k, msg in (("disableDeletedAccounts", "use statusAndThresholdConfig instead"),
                   ("disableDeletedEntitlements", "use statusAndThresholdConfig instead")):
        if c.get(k) is True:
            rep.warn(jp(path, k), "%s is obsolete - the handbook says set it to false (%s)." % (k, msg))
    ip = c.get("inputParams")
    order = c.get("callOrder", 0)
    url = h.get("url", "") if isinstance(h, dict) else ""
    if isinstance(ip, dict):
        if kind == "account" and ip.get("dependentCall") is True and isinstance(url, str) and "${" not in url:
            rep.warn(jp(path, "http.url"), "Dependent call URL has no binding (e.g. ${accountName}) - it will "
                                           "call the same URL for every account.")
        en = ip.get("entitlementname")
        if en is not None and ent_type and en != ent_type:
            rep.warn(jp(jp(path, "inputParams"), "entitlementname"),
                     "entitlementname '%s' differs from the entitlement type '%s'." % (en, ent_type))
    elif isinstance(order, int) and order > 0 and isinstance(url, str) and "${" in url and kind == "account":
        rep.info(jp(path, "inputParams"), "Call uses a binding but has no inputParams.dependentCall=true.")
    check_pagination(rep, c.get("pagination"), jp(path, "pagination"))
    if kind == "acctEnt":
        cpt = ctx.get("_acct_pt")
        need = {"httpEntToAcct": ("acctIdPath", "acctKeyField", "entKeyField"),
                "httpAcctToEnt": ("entIdPath", "acctKeyField", "entKeyField"),
                "http": ("acctIdPath", "entIdPath", "acctKeyField", "entKeyField")}.get(cpt, ())
        for k in need:
            if k not in c:
                rep.warn(jp(path, k), "'%s' is expected for processingType %s." % (k, cpt))
        if cpt in ("httpEntToAcct", "httpAcctToEnt") and isinstance(url, str) and "${id}" not in url:
            rep.warn(jp(path, "http.url"), "%s calls the API once per %s - put ${id} in the url."
                     % (cpt, "entitlement" if cpt == "httpEntToAcct" else "account"))
    if kind == "owner":
        for k in ("ownerIdPath", "entIdPath", "ownerKeyField"):
            if k not in c:
                rep.warn(jp(path, k), "'%s' is expected for entitlement-owner calls." % k)
    if kind == "entMap":
        for k in ("ent1IdPath", "ent2IdPath", "targetEntType", "mappingTypes"):
            if k not in c:
                rep.warn(jp(path, k), "'%s' is expected for entitlement-mapping calls." % k)
        mt = c.get("mappingTypes")
        vals = mt if isinstance(mt, list) else ([mt] if isinstance(mt, str) else [])
        for v in vals:
            if v not in ("ENTMAP", "ENT2"):
                rep.error(jp(path, "mappingTypes"), "mappingTypes '%s' is invalid (ENTMAP or ENT2)." % v)
        tt = c.get("targetEntType")
        if tt and ctx.get("ent_types") is not None and tt not in ctx["ent_types"]:
            rep.warn(jp(path, "targetEntType"), "targetEntType '%s' is not defined in entitlementParams.entTypes."
                     % tt)
    check_responses(rep, c.get("successResponses"), jp(path, "successResponses"))


def check_call_orders(rep, calls, path):
    orders = [(n, c.get("callOrder")) for n, c in calls.items() if isinstance(c, dict)]
    vals = [o for _, o in orders if isinstance(o, int)]
    if vals and min(vals) != 0:
        rep.warn(path, "Lowest callOrder is %d; the first call should be 0." % min(vals))
    seen = {}
    for n, o in orders:
        if isinstance(o, int):
            if o in seen:
                rep.info(jp(path, n), "callOrder %d is shared with '%s' - make sure the intended order is clear."
                         % (o, seen[o]))
            seen[o] = n


def v_params_block(rep, blk, path, kind, ctx):
    if blk in (None, {}):
        return
    if not isinstance(blk, dict):
        rep.error(path, "Must be an object.")
        return
    check_unknown_keys(rep, blk, path, PARAMS_KEYS, path.split(".")[-1])
    pt = blk.get("processingType")
    allowed = MAPPING_PROCESSING if kind == "acctEnt" else IMPORT_PROCESSING
    if pt is None:
        if kind in ("account", "entitlement"):
            rep.warn(jp(path, "processingType"), "processingType is missing (use \"SequentialAndIterative\").")
    elif pt not in allowed:
        s = suggest(pt, allowed)
        rep.error(jp(path, "processingType"), "processingType '%s' is not valid here." % pt,
                  ("Did you mean '%s'?" % s) if s else "Use one of: " + ", ".join(allowed))
    conn = blk.get("connection")
    if conn is not None:
        check_conn_ref(rep, conn, jp(path, "connection"), ctx)
    for k in ("successResponses", "unsuccessResponses"):
        check_responses(rep, blk.get(k), jp(path, k))
    if "doNotChangeIfFailed" in blk and not isinstance(blk["doNotChangeIfFailed"], bool):
        rep.warn(jp(path, "doNotChangeIfFailed"), "doNotChangeIfFailed must be true/false.")
    if kind == "acctEnt" and pt in ("acctToEntMapping", "entToAcctMapping"):
        _check_mapping_source(rep, pt, path, ctx)
        if "entTypes" in blk:
            rep.info(jp(path, "entTypes"), "With block-level processingType '%s' entTypes are not needed." % pt)
        return
    if kind == "account":
        calls = blk.get("call")
        if not isinstance(calls, dict) or not calls:
            rep.error(jp(path, "call"), "accountParams.call must be an object of named calls (call1, call2, ...).")
            return
        check_call_orders(rep, calls, jp(path, "call"))
        for n, c in calls.items():
            check_import_call(rep, n, c, jp(jp(path, "call"), n), "account", ctx, conn)
        mapped = set()
        for c in calls.values():
            if isinstance(c, dict) and isinstance(c.get("colsToPropsMap"), dict):
                mapped |= set(c["colsToPropsMap"])
        ctx["account_mapped"] = mapped
        check_threshold(rep, blk.get("statusAndThresholdConfig"), jp(path, "statusAndThresholdConfig"), mapped)
        if "createUsers" in blk and not isinstance(blk["createUsers"], bool):
            rep.warn(jp(path, "createUsers"), "createUsers must be true/false.")
        aem = blk.get("acctEntMappings")
        if aem is not None:
            store = any(isinstance(c, dict) and isinstance(c.get("colsToPropsMap"), dict) and any(
                isinstance(v, str) and v.startswith("STORE#ACC#ENT#MAPPINGINFO") for v in c["colsToPropsMap"].values())
                for c in calls.values())
            if not store:
                rep.error(jp(path, "acctEntMappings"), "acctEntMappings requires an account call to map "
                          "\"customproperty31\": \"STORE#ACC#ENT#MAPPINGINFO~#~char\".")
            if isinstance(aem, dict):
                ctx["aem_types"] = list(aem)
                for t, mp in aem.items():
                    if isinstance(mp, dict) and mp.get("importAsEntitlement") is True and "colsToPropsMap" not in mp:
                        rep.warn(jp(jp(path, "acctEntMappings"), t), "importAsEntitlement is true but no "
                                                                     "colsToPropsMap is given.")
    else:
        ets = blk.get("entTypes")
        if not isinstance(ets, dict) or not ets:
            rep.error(jp(path, "entTypes"), "entTypes must be an object keyed by entitlement type name.")
            return
        orders = {}
        for t, et in ets.items():
            pe = jp(jp(path, "entTypes"), t)
            if not isinstance(et, dict):
                rep.error(pe, "Entitlement type '%s' must be an object." % t)
                continue
            check_unknown_keys(rep, et, pe, ENT_TYPE_KEYS + ["entTypeOrder"], "entType")
            if kind == "entitlement":
                eo = et.get("entTypeOrder")
                if eo is None:
                    rep.warn(jp(pe, "entTypeOrder"), "entTypeOrder is missing (0 for the first type).")
                elif not isinstance(eo, int) or isinstance(eo, bool):
                    rep.error(jp(pe, "entTypeOrder"), "entTypeOrder must be an integer.")
                elif eo in orders:
                    rep.warn(jp(pe, "entTypeOrder"), "entTypeOrder %d also used by '%s'." % (eo, orders[eo]))
                else:
                    orders[eo] = t
            calls = et.get("call")
            if calls is None and kind == "entitlement":
                rep.warn(jp(pe, "call"), "Entitlement type '%s' has no call - nothing will be imported for it." % t)
                continue
            if not isinstance(calls, dict) or not calls:
                rep.error(jp(pe, "call"), "call must be an object of named calls.")
                continue
            check_call_orders(rep, calls, jp(pe, "call"))
            for n, c in calls.items():
                cp = jp(jp(pe, "call"), n)
                if kind == "acctEnt":
                    cpt = c.get("processingType", pt) if isinstance(c, dict) else pt
                    if cpt is None:
                        rep.warn(jp(cp, "processingType"), "No processingType on this call or acctEntParams.",
                                 "One of: " + ", ".join(MAPPING_PROCESSING))
                    elif cpt not in MAPPING_PROCESSING:
                        s = suggest(cpt, MAPPING_PROCESSING)
                        rep.error(jp(cp, "processingType"), "processingType '%s' is not valid in acctEntParams."
                                  % cpt, ("Did you mean '%s'?" % s) if s else "One of: " + ", ".join(MAPPING_PROCESSING))
                    if cpt in ("acctToEntMapping", "entToAcctMapping"):
                        _check_mapping_source(rep, cpt, cp, ctx)
                        continue
                    ctx["_acct_pt"] = cpt
                check_import_call(rep, n, c, cp, kind, ctx, conn, ent_type=t)
            if isinstance(et.get("entOwnerMappings"), dict):
                ctx.setdefault("ent_aem_types", []).append(t)
            if isinstance(et.get("acctEntMappings"), dict):
                ctx.setdefault("ent_aem_types", []).append(t)
                m = (calls.get("call1") or next(iter(calls.values()), {})) if isinstance(calls, dict) else {}
                cols = m.get("colsToPropsMap", {}) if isinstance(m, dict) else {}
                if isinstance(cols, dict) and not any(isinstance(v, str) and "STORE#ACC#ENT#MAPPINGINFO" in v
                                                      for v in cols.values()):
                    rep.error(jp(pe, "acctEntMappings"), "acctEntMappings inside an entitlement type requires "
                              "\"acctEntMappingInfoColumnFromEnt\": \"STORE#ACC#ENT#MAPPINGINFO~#~char\" in its "
                              "colsToPropsMap.")
        if orders and min(orders) != 0:
            rep.warn(jp(path, "entTypes"), "Lowest entTypeOrder is %d; start at 0." % min(orders))


def _check_mapping_source(rep, pt, path, ctx):
    if pt == "acctToEntMapping" and not ctx.get("aem_types"):
        rep.warn(path, "acctToEntMapping needs accountParams.acctEntMappings (plus the "
                       "STORE#ACC#ENT#MAPPINGINFO mapping in an account call).")
    if pt == "entToAcctMapping" and not ctx.get("ent_aem_types"):
        rep.warn(path, "entToAcctMapping needs acctEntMappings (or entOwnerMappings) inside an entitlementParams "
                       "entitlement type, plus acctEntMappingInfoColumnFromEnt in its colsToPropsMap.")


def v_import(rep, obj, ctx):
    if not isinstance(obj, dict):
        rep.error("$", "ImportAccountEntJSON must be an object.")
        return
    check_unknown_keys(rep, obj, "$", IMPORT_ROOT_KEYS, "ImportAccountEntJSON root")
    ep = obj.get("entitlementParams")
    if isinstance(ep, dict) and isinstance(ep.get("entTypes"), dict):
        ctx["ent_types"] = list(ep["entTypes"])
    v_params_block(rep, obj.get("accountParams"), "$.accountParams", "account", ctx)
    v_params_block(rep, ep, "$.entitlementParams", "entitlement", ctx)
    v_params_block(rep, obj.get("acctEntParams"), "$.acctEntParams", "acctEnt", ctx)
    v_params_block(rep, obj.get("entOwnerParams"), "$.entOwnerParams", "owner", ctx)
    v_params_block(rep, obj.get("entMappingParams"), "$.entMappingParams", "entMap", ctx)
    gs = obj.get("globalSettings")
    if isinstance(gs, dict) and "dateFormat" in gs and gs["dateFormat"] != "yyyy-MM-dd HH:mm:ss":
        rep.warn("$.globalSettings.dateFormat", "Saviynt only supports 'yyyy-MM-dd HH:mm:ss' here.")
    if not any(isinstance(obj.get(k), dict) and obj.get(k) for k in IMPORT_ROOT_KEYS[:5]):
        rep.warn("$", "No import block has content (accountParams/entitlementParams/...).")


def v_import_user(rep, obj, ctx):
    if not isinstance(obj, dict):
        rep.error("$", "ImportUserJSON must be an object.")
        return
    check_unknown_keys(rep, obj, "$", USER_IMPORT_KEYS, "ImportUserJSON")
    if obj.get("type") == "multiCall":
        calls = obj.get("call")
        if not isinstance(calls, list) or not calls:
            rep.error("$.call", "multiCall requires a non-empty call list.")
            return
        has_user = False
        for i, c in enumerate(calls):
            p = jp("$.call", i)
            if not isinstance(c, dict):
                rep.error(p, "Each call must be an object.")
                continue
            v_user_call(rep, c, p, ctx)
            if isinstance(c.get("colsToPropsMap"), dict) and "username" in c["colsToPropsMap"]:
                has_user = True
        if not has_user:
            rep.error("$.call", "No call maps 'username' - it is mandatory and must be unique.")
    else:
        v_user_call(rep, obj, "$", ctx)
        if isinstance(obj.get("colsToPropsMap"), dict) and "username" not in obj["colsToPropsMap"]:
            rep.error("$.colsToPropsMap", "'username' must be mapped - it is mandatory and must be unique.")
        if "userResponsePath" not in obj:
            rep.warn("$.userResponsePath", "userResponsePath is missing (path to the user list, \"\" if root).")


def v_user_call(rep, c, p, ctx):
    check_conn_ref(rep, c.get("connection"), jp(p, "connection"), ctx)
    if "connection" not in c:
        rep.error(jp(p, "connection"), "connection is required.")
    check_url(rep, c.get("url"), jp(p, "url"))
    check_method(rep, c.get("httpMethod"), jp(p, "httpMethod"))
    check_headers(rep, c.get("httpHeaders"), jp(p, "httpHeaders"), "import")
    check_content_type(rep, c.get("httpContentType"), jp(p, "httpContentType"))
    if "colsToPropsMap" not in c:
        rep.error(jp(p, "colsToPropsMap"), "colsToPropsMap is required.")
    check_mapping(rep, c.get("colsToPropsMap"), jp(p, "colsToPropsMap"), USER_COLS, "colsToPropsMap")
    check_responses(rep, c.get("successResponses"), jp(p, "successResponses"))
    check_pagination(rep, c.get("pagination"), jp(p, "pagination"))
    for k in ("url", "httpParams"):
        check_bindings(rep, c.get(k), jp(p, k), {"kind": "import"})


def v_threshold(rep, obj, ctx):
    if not isinstance(obj, dict):
        rep.error("$", "STATUS_THRESHOLD_CONFIG must be an object.")
        return
    if "statusAndThresholdConfig" in obj:
        check_unknown_keys(rep, obj, "$", ["statusAndThresholdConfig"], "STATUS_THRESHOLD_CONFIG root")
        check_threshold(rep, obj["statusAndThresholdConfig"], "$.statusAndThresholdConfig")
    else:
        rep.warn("$", "Wrap the settings in {\"statusAndThresholdConfig\": {...}}.")
        check_threshold(rep, obj, "$")


def v_prov_call(rep, c, p, ctx, typ, names_before, all_names):
    check_unknown_keys(rep, c, p, PROV_CALL_KEYS, "provisioning call")
    for k in ("name", "connection", "url", "httpMethod"):
        if k not in c:
            rep.error(jp(p, k), "'%s' is required in every call." % k)
    check_conn_ref(rep, c.get("connection"), jp(p, "connection"), ctx)
    check_url(rep, c.get("url"), jp(p, "url"))
    check_method(rep, c.get("httpMethod"), jp(p, "httpMethod"))
    check_headers(rep, c.get("httpHeaders"), jp(p, "httpHeaders"), "provisioning")
    check_content_type(rep, c.get("httpContentType"), jp(p, "httpContentType"))
    hp = c.get("httpParams")
    if isinstance(hp, (dict, list)):
        rep.warn(jp(p, "httpParams"), "Provisioning httpParams is normally a JSON-encoded string.",
                 "Run `savirest.py format --pack-params` to convert it.")
    elif isinstance(hp, str):
        body_json_check(rep, hp, jp(p, "httpParams"), c.get("httpContentType"))
    bctx = {"kind": "ticket" if typ in ("CreateTicketJSON", "TicketStatusJSON") else "provisioning",
            "calls": names_before, "all_calls": all_names}
    for k in ("url", "httpParams", "httpMethod", "callCondition"):
        check_bindings(rep, c.get(k), jp(p, k), bctx)
    for k, v in (c.get("httpHeaders") or {}).items() if isinstance(c.get("httpHeaders"), dict) else []:
        check_bindings(rep, v, jp(jp(p, "httpHeaders"), k), bctx)
    if "successResponses" not in c and "unsuccessResponses" not in c and typ != "TicketStatusJSON":
        rep.info(jp(p, "successResponses"), "No successResponses defined - consider listing the expected status "
                                            "codes so failures are detected.")
    check_responses(rep, c.get("successResponses"), jp(p, "successResponses"))
    check_responses(rep, c.get("unsuccessResponses"), jp(p, "unsuccessResponses"))
    if "showResponse" in c and not isinstance(c["showResponse"], bool):
        rep.warn(jp(p, "showResponse"), "showResponse must be true/false.")
    if typ not in ("CreateAccountJSON", "ProvisioningJSON") and ("callCondition" in c or "callListPath" in c):
        rep.warn(p, "callCondition / callListPath are only supported in CreateAccountJSON.")
    if "callListPath" in c and isinstance(c.get("url"), str) and "${childresponse" not in c["url"]:
        rep.info(jp(p, "url"), "callListPath is set; use ${childresponse...} in the url to bind each list item.")


def v_provisioning(rep, obj, ctx, typ):
    if not isinstance(obj, dict):
        rep.error("$", "%s must be an object." % typ)
        return
    check_unknown_keys(rep, obj, "$", PROV_ROOT_KEYS, typ)
    if typ == "UpdateUserJSON":
        acts = obj.get("actions")
        if not isinstance(acts, dict) or not acts:
            rep.error("$.actions", "UpdateUserJSON needs actions: {\"<Action Name>\": {\"call\": [...]}}.")
            return
        for an, a in acts.items():
            pa = jp("$.actions", an)
            if not isinstance(a, dict) or not isinstance(a.get("call"), list) or not a["call"]:
                rep.error(pa, "Action '%s' needs a non-empty call list." % an)
                continue
            _prov_calls(rep, a["call"], jp(pa, "call"), ctx, typ)
            if not any(isinstance(c, dict) and c.get("name") == an for c in a["call"]):
                rep.info(jp(pa, "call"), "Handbook: the call name should match the action name ('%s')." % an)
        return
    calls = obj.get("call")
    if not isinstance(calls, list) or not calls:
        rep.error("$.call", "'call' must be a non-empty list of call objects.")
        return
    names = _prov_calls(rep, calls, "$.call", ctx, typ)

    if typ == "CreateAccountJSON":
        aip = obj.get("accountIdPath")
        if aip is None:
            rep.error("$.accountIdPath", "accountIdPath is mandatory for CreateAccountJSON.",
                      "e.g. \"call1.message.id\", or \"accountName\" when the API returns no body.")
        elif isinstance(aip, str):
            _check_resp_path(rep, aip, "$.accountIdPath", names)
        rc = obj.get("responseColsToPropsMap")
        if rc is not None:
            check_mapping(rep, rc, "$.responseColsToPropsMap", ACCOUNT_COLS, "responseColsToPropsMap")
            if isinstance(rc, dict):
                for col, v in rc.items():
                    if isinstance(v, str):
                        _check_resp_path(rep, v.split("~#~")[0], jp("$.responseColsToPropsMap", col), names)
    if typ in ("AddAccessJSON", "RemoveAccessJSON"):
        ets = ctx.get("ent_types")
        for i, c in enumerate(calls):
            if isinstance(c, dict) and ets is not None and c.get("name") not in ets:
                rep.warn(jp(jp("$.call", i), "name"), "Call name '%s' must equal an entitlement type (%s)."
                         % (c.get("name"), ", ".join(ets)))
        if ets is None:
            rep.info("$.call", "Each call's name must equal the entitlement type it provisions.")
    if typ == "ChangePassJSON":
        blob = json.dumps(calls)
        if "${password" not in blob and "${randompassword" not in blob.lower():
            rep.warn("$.call", "No ${password} binding found - the new password is never sent.")
    if typ in ("EnableAccountJSON", "DisableAccountJSON", "RemoveAccountJSON", "UpdateAccountJSON", "ChangePassJSON"):
        blob = json.dumps(calls)
        if "account." not in blob and "accountName" not in blob:
            rep.info("$.call", "No ${account.*} binding found - how does the call identify the account?")
    if typ == "CreateTicketJSON":
        root = obj.get("ticketIdPath", obj.get("ticketidPath"))
        incall = any(isinstance(c, dict) and ("ticketIdPath" in c or "ticketidPath" in c) for c in calls)
        if root is None and not incall:
            rep.error("$.ticketIdPath", "ticketIdPath is mandatory (path to the new ticket id in the response).")
    if typ == "TicketStatusJSON":
        for k in ("ticketStatusPath", "ticketStatusValue"):
            if k not in obj and not any(isinstance(c, dict) and k in c for c in calls):
                rep.error("$." + k, "%s is mandatory for TicketStatusJSON." % k)
        for i, c in enumerate(calls):
            v = c.get("ticketStatusValue") if isinstance(c, dict) else None
            if v is not None and not isinstance(v, list):
                rep.warn(jp(jp("$.call", i), "ticketStatusValue"), "ticketStatusValue should be a list, e.g. "
                                                                   "[\"Closed\",\"closed\"].")


def _prov_calls(rep, calls, path, ctx, typ):
    names = [c.get("name") for c in calls if isinstance(c, dict) and isinstance(c.get("name"), str)]
    before = []
    for i, c in enumerate(calls):
        p = jp(path, i)
        if not isinstance(c, dict):
            rep.error(p, "Each call must be an object.")
            continue
        v_prov_call(rep, c, p, ctx, typ, list(before), names)
        if isinstance(c.get("name"), str):
            before.append(c["name"])
    if typ not in ("AddAccessJSON", "RemoveAccessJSON"):
        seen = set()
        for i, n in enumerate(names):
            if n in seen:
                rep.info(jp(path, i), "Call name '%s' is used more than once; later references become %s1, %s2..."
                         % (n, n, n))
            seen.add(n)
    return names


def _check_resp_path(rep, s, path, names):
    if s.startswith("#CONST#") or s.startswith("${") or s in ("accountName",):
        return
    head = s.split(".")[0]
    if not _call_ref_ok(head, names):
        rep.error(path, "'%s' should start with a call name (%s), e.g. call1.message.id." % (s, ", ".join(names)))
    elif ".message" not in s and "." in s:
        rep.warn(path, "Response paths are usually <callName>.message.<field> - '%s' has no .message." % s)


def v_fragment(rep, obj, ctx):
    for k, v in obj.items():
        p = jp("$", k)
        if k == "pagination":
            check_pagination(rep, v, p)
        elif k in ("colsToPropsMap", "responseColsToPropsMap"):
            check_mapping(rep, v, p, [], k)
        elif k in ("successResponses", "unsuccessResponses"):
            check_responses(rep, v, p)
        elif k == "http":
            if isinstance(v, dict):
                check_http(rep, v, p, {"kind": "import"})
        elif k == "entThresholdValue":
            check_threshold(rep, {k: v}, "$")


VALIDATORS = {
    "Fragment": v_fragment,
    "ConnectionJSON": v_connection,
    "ImportAccountEntJSON": v_import,
    "ImportUserJSON": v_import_user,
    "StatusThresholdConfig": v_threshold,
}


def validate_obj(obj, typ, ctx):
    rep = Report()
    report_dups(rep, obj)
    if typ in VALIDATORS:
        VALIDATORS[typ](rep, obj, ctx)
    else:
        v_provisioning(rep, obj, ctx, typ)
    check_placeholders(rep, obj)
    return rep


# --------------------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------------------

def _walk_params(obj, fn, parent_key=None):
    if isinstance(obj, dict):
        for k in list(obj):
            if k == "httpParams":
                obj[k] = fn(obj[k])
            else:
                _walk_params(obj[k], fn, k)
    elif isinstance(obj, list):
        for v in obj:
            _walk_params(v, fn, parent_key)


def unpack_params(obj, counter):
    def fn(v):
        if isinstance(v, str) and v.strip()[:1] in "{[":
            try:
                parsed = json.loads(v)
                counter.append(1)
                return parsed
            except ValueError:
                return v
        return v
    _walk_params(obj, fn)


def pack_params(obj, counter):
    def fn(v):
        if isinstance(v, (dict, list)):
            counter.append(1)
            return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
        return v
    _walk_params(obj, fn)


def dump(obj, indent=2, minify=False):
    if minify:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(obj, ensure_ascii=False, indent=indent)


# --------------------------------------------------------------------------------------
# Summary
# --------------------------------------------------------------------------------------

def summarize(obj, typ):
    L = ["Type: %s - %s" % (typ, TYPES.get(typ, ""))]

    def call_line(name, c, http=None):
        h = http if http is not None else c
        return "  %-14s %-11s %s" % (name, h.get("httpMethod", "?"), h.get("url", ""))

    if typ == "ConnectionJSON":
        for n, a in (obj.get("authentications") or {}).items():
            L.append("  auth '%s': %s  token<-%s  %s" % (n, a.get("authType"), a.get("tokenResponsePath", "-"),
                                                       a.get("url", "")))
    elif typ == "ImportAccountEntJSON":
        for blk in IMPORT_ROOT_KEYS[:5]:
            b = obj.get(blk)
            if not b:
                continue
            L.append("%s (connection=%s, processingType=%s)" % (blk, b.get("connection", "-"),
                                                                b.get("processingType", "-")))
            groups = [("", b.get("call"))] if blk == "accountParams" else \
                [(t, (et or {}).get("call")) for t, et in (b.get("entTypes") or {}).items()]
            for t, calls in groups:
                if t:
                    L.append("  entType %s" % t)
                for n, c in sorted((calls or {}).items(), key=lambda kv: (kv[1] or {}).get("callOrder", 0)):
                    L.append(call_line("%s[%s]" % (n, c.get("callOrder", "?")), c, c.get("http") or {}))
                    m = c.get("colsToPropsMap") or {}
                    if m:
                        L.append("      key=%s  list=%r  maps: %s" % (c.get("keyField"), c.get("listField"),
                                 ", ".join("%s<-%s" % (k, str(v).split("~#~")[0]) for k, v in list(m.items())[:8])
                                 + (" ..." if len(m) > 8 else "")))
                    if c.get("pagination"):
                        L.append("      pagination: %s" % ", ".join(c["pagination"]))
    elif typ == "UpdateUserJSON":
        for an, a in (obj.get("actions") or {}).items():
            L.append("  action '%s'" % an)
            for c in a.get("call", []):
                L.append(call_line(c.get("name", "?"), c))
    elif typ == "StatusThresholdConfig":
        cfg = obj.get("statusAndThresholdConfig", obj)
        for k, v in cfg.items():
            L.append("  %s = %s" % (k, json.dumps(v)))
    else:
        calls = obj.get("call") if isinstance(obj.get("call"), list) else []
        if typ == "ImportUserJSON" and not calls:
            calls = [dict(obj, name="(single)")]
        for c in calls:
            L.append(call_line(c.get("name", "?"), c))
            hp = c.get("httpParams")
            if isinstance(hp, str) and "${" in hp:
                b = sorted({e[2].strip()[:50] for e in find_expressions(hp) if e[1]})
                L.append("      bindings: " + ", ".join(b[:10]) + (" ..." if len(b) > 10 else ""))
        for k in ("accountIdPath", "ticketIdPath", "ticketidPath", "userResponsePath"):
            if k in obj:
                L.append("  %s: %s" % (k, obj[k]))
    return "\n".join(L)


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------

def plugin_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve_type(t):
    if not t:
        return None
    k = t.replace("-", "").replace(" ", "").lower()
    if k in TYPE_ALIASES:
        return TYPE_ALIASES[k]
    if k.endswith("json") and k[:-4] in TYPE_ALIASES:
        return TYPE_ALIASES[k[:-4]]
    raise SystemExit("Unknown type '%s'. Run `savirest.py types`." % t)


def read_input(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def load_connections(path):
    obj, _, err = load_json(read_input(path), repair=True)
    if err or not isinstance(obj, dict) or not isinstance(obj.get("authentications"), dict):
        raise SystemExit("--connection file %s is not a valid ConnectionJSON." % path)
    return list(obj["authentications"])


def print_report(fname, typ, detected, rep, as_json=False):
    if as_json:
        return {"file": fname, "type": typ, "detected": detected, "errors": rep.count("ERROR"),
                "warnings": rep.count("WARN"), "info": rep.count("INFO"), "findings": rep.items}
    print("== %s  [%s%s]" % (fname, typ, " (auto-detected)" if detected else ""))
    items = sorted(rep.items, key=lambda i: Report.SEV_ORDER[i["severity"]])
    for it in items:
        print("  %-5s %s\n        %s" % (it["severity"], it["path"], it["message"]))
        if it.get("hint"):
            print("        -> %s" % it["hint"])
    print("  Result: %d error(s), %d warning(s), %d info" % (rep.count("ERROR"), rep.count("WARN"),
                                                             rep.count("INFO")))
    return None


def cmd_validate(a):
    ctx_base = {}
    if a.connection:
        ctx_base["connections"] = load_connections(a.connection)
    if a.ent_types:
        ctx_base["ent_types"] = [x.strip() for x in a.ent_types.split(",") if x.strip()]
    worst = 0
    out = []
    for f in a.files:
        text = read_input(f)
        obj, notes, err = load_json(text, repair=a.repair)
        if err:
            ctx, hint = err
            if a.json:
                out.append({"file": f, "type": None, "parseError": ctx, "hint": hint})
            else:
                print("== %s\n  ERROR  JSON syntax: %s" % (f, ctx))
                if hint:
                    print("        -> %s" % hint)
            worst = 2
            continue
        typ = resolve_type(a.type)
        detected = False
        if not typ:
            typ = detect_type(obj)
            detected = True
            if not typ and isinstance(obj, dict) and {"url", "httpMethod"} <= set(obj) and "name" in obj:
                obj = {"call": [obj]}
                notes.append(("INFO", "$", "Input is a single call object; validated it as call[0] of a "
                                           "provisioning JSON."))
                typ = "ProvisioningJSON"
        if not typ:
            msg = "Could not detect the JSON type; pass --type (see `savirest.py types`)."
            if a.json:
                out.append({"file": f, "type": None, "error": msg})
            else:
                print("== %s\n  ERROR  %s" % (f, msg))
            worst = 2
            continue
        ctx = dict(ctx_base)
        rep = validate_obj(obj, typ, ctx)
        for sev, p, m in notes:
            rep.add(sev, p, m)
        r = print_report(f, typ, detected, rep, a.json)
        if r:
            out.append(r)
        if rep.count("ERROR") or (a.strict and rep.count("WARN")):
            worst = max(worst, 1)
    if a.json:
        print(json.dumps(out if len(out) != 1 else out[0], indent=2))
    return worst


def cmd_format(a):
    text = read_input(a.file)
    obj, notes, err = load_json(text, repair=a.repair)
    if err:
        ctx, hint = err
        sys.stderr.write("JSON syntax error: %s\n" % ctx)
        if hint:
            sys.stderr.write("-> %s\n" % hint)
        return 2
    for _, _, m in notes:
        sys.stderr.write(m + "\n")
    typ = resolve_type(a.type) or detect_type(obj)
    n = []
    if a.unpack_params:
        unpack_params(obj, n)
        sys.stderr.write("Unpacked %d httpParams string(s) into objects.\n" % len(n))
    if a.pack_params:
        if typ == "ConnectionJSON":
            sys.stderr.write("ConnectionJSON httpParams stay objects; nothing packed.\n")
        else:
            pack_params(obj, n)
            sys.stderr.write("Packed %d httpParams object(s) into strings.\n" % len(n))
    s = dump(obj, a.indent, a.minify)
    target = a.file if a.in_place else a.output
    if target and target != "-":
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(s + "\n")
        sys.stderr.write("Wrote %s\n" % target)
    else:
        print(s)
    return 0


def cmd_summary(a):
    obj, notes, err = load_json(read_input(a.file), repair=True)
    if err:
        print("JSON syntax error: %s" % err[0])
        return 2
    typ = resolve_type(a.type) or detect_type(obj) or "ProvisioningJSON"
    print(summarize(obj, typ))
    return 0


def templates_dir():
    return os.path.join(plugin_root(), "templates")


def cmd_scaffold(a):
    d = templates_dir()
    names = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []
    if a.list or not a.template:
        print("Templates:\n  " + "\n  ".join(names))
        return 0
    name = a.template.lower()
    if name not in names:
        m = difflib.get_close_matches(name, names, n=3, cutoff=0.4)
        raise SystemExit("No template '%s'.%s" % (a.template, (" Did you mean: " + ", ".join(m)) if m else ""))
    with open(os.path.join(d, name + ".json"), encoding="utf-8") as f:
        s = f.read()
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
        sys.stderr.write("Wrote %s\n" % a.output)
    else:
        sys.stdout.write(s)
    return 0


def cmd_types(a):
    for t, d in TYPES.items():
        print("  %-22s %s" % (t, d))
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="savirest.py", description="Saviynt REST connector JSON toolkit")
    ap.add_argument("--version", action="version", version=VERSION)
    sp = ap.add_subparsers(dest="cmd")

    v = sp.add_parser("validate", help="validate one or more JSON files")
    v.add_argument("files", nargs="+")
    v.add_argument("--type", "-t")
    v.add_argument("--connection", "-c", help="ConnectionJSON file to cross-check 'connection' names")
    v.add_argument("--ent-types", help="comma list of entitlement types (checks Add/RemoveAccess call names)")
    v.add_argument("--repair", action="store_true", help="auto-fix copy/paste damage before validating")
    v.add_argument("--strict", action="store_true", help="treat warnings as errors")
    v.add_argument("--json", action="store_true", help="machine-readable output")

    f = sp.add_parser("format", help="pretty-print / minify / repair / pack or unpack httpParams")
    f.add_argument("file")
    f.add_argument("--type", "-t")
    f.add_argument("--indent", type=int, default=2)
    f.add_argument("--minify", action="store_true")
    f.add_argument("--repair", action="store_true")
    g = f.add_mutually_exclusive_group()
    g.add_argument("--pack-params", action="store_true", help="httpParams objects -> escaped strings")
    g.add_argument("--unpack-params", action="store_true", help="httpParams strings -> objects (for reading)")
    g2 = f.add_mutually_exclusive_group()
    g2.add_argument("-o", "--output")
    g2.add_argument("--in-place", action="store_true")

    s = sp.add_parser("summary", help="explain what a JSON does")
    s.add_argument("file")
    s.add_argument("--type", "-t")

    sc = sp.add_parser("scaffold", help="print a starter template")
    sc.add_argument("template", nargs="?")
    sc.add_argument("--list", action="store_true")
    sc.add_argument("-o", "--output")

    sp.add_parser("types", help="list supported JSON types")

    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 2
    return {"validate": cmd_validate, "format": cmd_format, "summary": cmd_summary,
            "scaffold": cmd_scaffold, "types": cmd_types}[a.cmd](a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
