#!/usr/bin/env python3
"""
scripts/test_api.py — smoke & security tests for the AI Project Manager backend
===============================================================================
FUTURE ME — READ THIS FIRST:
  This script talks to your RUNNING Django server and verifies the backend
  still follows the rules in the SRS (SRS.md):
    - login works for all 10 demo accounts            (FR-AUTH-001)
    - bad credentials / bad tokens are rejected       (FR-AUTH-003, 004)
    - refresh + logout + blacklisting work            (FR-AUTH-006)
    - the team directory hides nothing sensitive      (FR-TEAM-003)
    - projects are visible only to the right roles    (FR-PERM-001, 002)
    - tasks are visible only to the right roles       (FR-PERM-003)
    - guessing someone else's ID leaks nothing        (FR-PERM-005)

  Every check prints PASS or FAIL. A FAIL means either:
    (a) there is a bug in the backend (see PROJECT_GUIDE.md section 7 for
        the known ones), or
    (b) the URL prefix in CONFIG below doesn't match your config/urls.py.

REQUIREMENTS:
    pip install requests
    python manage.py runserver        (in another terminal)
    demo seed data loaded (10 users, 3 projects, 12 tasks)

USAGE:
    python scripts/test_api.py                        # default host below
    python scripts/test_api.py http://127.0.0.1:8000  # custom host/prefix

EXIT CODES:  0 = all passed - 1 = failures - 2 = server/login unreachable
===============================================================================
"""

import sys

import requests

# ---------------------------------------------------------------------------
# CONFIG — the ONLY part you should ever need to edit.
# These paths assume the apps are mounted at the server root. If you use a
# prefix like /api/v1/, either change it here or run:
#     python scripts/test_api.py http://127.0.0.1:8000/api/v1
# ---------------------------------------------------------------------------
HOST = "http://127.0.0.1:8000"


def build_urls(host):
    h = host.rstrip("/")
    return {
        # Users / Auth app
        "login": h + "/auth/login/",  # <-- adjust to your path
        "register": h + "/auth/register/",
        "profile": h + "/auth/profile/",
        "refresh": h + "/auth/token/refresh/",
        "logout": h + "/auth/logout/",
        "team": h + "/auth/team/",
        "team_detail": h + "/auth/team/{reference}",
        # Projects app
        "projects": h + "/projects/",  # <-- adjust to your path
        "project_detail": h + "/projects/{pk}/",
        "project_tasks": h + "/projects/{pk}/tasks/",
        # Tasks app
        "tasks": h + "/tasks/",  # <-- adjust to your path
        "task_detail": h + "/tasks/{pk}/",
        "my_tasks": h + "/tasks/my-tasks/",
    }


URLS = build_urls(HOST)

DEMO_PASSWORD = "Demo123!"  # demo-only credentials (SRS section 10)

# (label, email, role, reference, full name)
# (label, email, role, reference, full name)
DEMO_USERS = [
    ("Admin", "admin@crm.com", "ADMIN", "AD-1", "Ahmed Faraz"),
    ("Ayesha", "ayesha@novaworks.com", "MANAGER", "MA-3", "Ayesha Khan"),
    ("Bilal", "bilal@novaworks.com", "MANAGER", "MA-2", "Bilal Ahmed"),
    ("Hina", "hina@novaworks.com", "MANAGER", "MA-1", "Hina Malik"),
    ("Ali", "ali@novaworks.com", "AGENT", "AG-6", "Ali Raza"),
    ("Hamza", "hamza@novaworks.com", "AGENT", "AG-7", "Hamza Shah"),
    ("Sara", "sara@novaworks.com", "AGENT", "AG-8", "Sara Noor"),
    ("Usman", "usman@novaworks.com", "AGENT", "AG-9", "Usman Tariq"),
    ("Zain", "zain@novaworks.com", "AGENT", "AG-10", "Zain Abbas"),
    ("Maryam", "maryam@novaworks.com", "AGENT", "AG-11", "Maryam Asif"),
]

REF_TO_LABEL = {ref: label for label, _, _, ref, _ in DEMO_USERS}

# ---------------------------------------------------------------------------
# Tiny test framework
# ---------------------------------------------------------------------------
PASSED = 0
FAILED = 0
FAILURES = []


def check(name, ok, hint=""):
    global PASSED, FAILED
    if ok:
        PASSED += 1
        print("  [PASS] " + name)
    else:
        FAILED += 1
        FAILURES.append((name, hint))
        print("  [FAIL] " + name)
        if hint:
            print("         -> " + hint)


def section(title):
    print()
    print("-" * 74)
    print(title)
    print("-" * 74)


def jbody(response):
    """Response body as dict/list, or {} if it isn't JSON."""
    try:
        return response.json()
    except ValueError:
        return {}


def bearer(access_token):
    return {"Authorization": "Bearer " + str(access_token)}


def u(name, **kw):
    return URLS[name].format(**kw)


def login(email, password=DEMO_PASSWORD):
    """POST /login/ -> (response, access_token, refresh_token)."""
    r = requests.post(
        URLS["login"], json={"email": email, "password": password}, timeout=15
    )
    body = jbody(r)
    # NOTE: your login view returns the tokens under keys WITH SPACES:
    # "access token" / "refresh token"
    access = body.get("access token") or body.get("access") or body.get("access_token")
    refresh = (
        body.get("refresh token") or body.get("refresh") or body.get("refresh_token")
    )
    return r, access, refresh


# ---------------------------------------------------------------------------
# 1. LOGIN
# ---------------------------------------------------------------------------
def test_login_all_users(tokens):
    section("1. LOGIN — every seeded account can authenticate (FR-AUTH-001/002)")
    for label, email, role, ref, full_name in DEMO_USERS:
        r, access, refresh = login(email)
        ok = r.status_code in (200, 202) and access and refresh
        check(
            "login %-7s (%-7s %s) returns a token pair" % (label, role, ref),
            ok,
            "status=%s body=%s" % (r.status_code, jbody(r)),
        )
        tokens[label] = (access, refresh)


# ---------------------------------------------------------------------------
# 2. NEGATIVE AUTH
# ---------------------------------------------------------------------------
def test_bad_credentials():
    section("2. BAD CREDENTIALS & BAD TOKENS (FR-AUTH-003 / FR-AUTH-004)")

    r1 = requests.post(
        URLS["login"],
        json={"email": "admin@crm.com", "password": "WrongPassword!"},
        timeout=15,
    )
    check(
        "login with wrong password -> 400",
        r1.status_code == 400,
        "status=%s" % r1.status_code,
    )

    r2 = requests.post(
        URLS["login"],
        json={"email": "ghost@novaworks.example", "password": "whatever"},
        timeout=15,
    )
    check(
        "login with unknown email -> 400",
        r2.status_code == 400,
        "status=%s" % r2.status_code,
    )

    e1 = str(jbody(r1).get("error", ""))
    e2 = str(jbody(r2).get("error", ""))
    check(
        "same error message for wrong password and unknown email "
        "(no user-enumeration, FR-AUTH-003)",
        e1 == e2,
        "messages differ: %r vs %r" % (e1, e2),
    )

    r = requests.get(u("profile"), timeout=15)
    check(
        "GET /profile/ without a token -> 401",
        r.status_code == 401,
        "status=%s" % r.status_code,
    )

    r = requests.get(
        u("profile"), headers={"Authorization": "Bearer not.a.jwt"}, timeout=15
    )
    check(
        "GET /profile/ with a garbage token -> 401",
        r.status_code == 401,
        "status=%s" % r.status_code,
    )


# ---------------------------------------------------------------------------
# 3. PROFILE
# ---------------------------------------------------------------------------
def test_profile(tokens):
    section("3. PROFILE (FR-AUTH-005) + no secrets in responses (FR-TEAM-003)")

    r = requests.get(u("profile"), headers=bearer(tokens["Ali"][0]), timeout=15)
    check(
        "GET /profile/ as an agent -> 200",
        r.status_code == 200,
        "status=%s" % r.status_code,
    )

    lowered = r.text.lower()
    check(
        "profile response contains no password/token/hash fields",
        "password" not in lowered and "token" not in lowered and "hash" not in lowered,
        "a secret leaked into the profile response!",
    )


# ---------------------------------------------------------------------------
# 4. REFRESH + LOGOUT
# ---------------------------------------------------------------------------
def test_refresh_and_logout(tokens):
    section("4. TOKEN REFRESH + LOGOUT (FR-AUTH-006)")

    # Use throwaway sessions (Sara, Ali) so other sections keep working.
    _, sara_access, sara_refresh = login("sara@novaworks.com")
    if not sara_refresh:
        check("setup: login Sara for refresh/logout tests", False, "login failed")
        return

    r = requests.post(u("refresh"), json={"refresh": sara_refresh}, timeout=15)
    body = jbody(r)
    check(
        "POST /token/refresh/ -> new access token (200)",
        r.status_code == 200 and (body.get("access") or body.get("access token")),
        "status=%s body=%s" % (r.status_code, body),
    )

    r = requests.post(u("logout"), headers=bearer(sara_access), json={}, timeout=15)
    check(
        "logout WITHOUT a refresh token -> 400",
        r.status_code == 400,
        "status=%s" % r.status_code,
    )

    # Ali tries to log out using SARA's refresh token -> must be rejected
    _, ali_access, ali_refresh = login("ali@novaworks.com")
    r = requests.post(
        u("logout"),
        headers=bearer(ali_access),
        json={"refresh": sara_refresh},
        timeout=15,
    )
    check(
        "logout using SOMEONE ELSE'S refresh token -> 400",
        r.status_code == 400,
        "status=%s" % r.status_code,
    )

    # Proper logout with Ali's own token
    r = requests.post(
        u("logout"),
        headers=bearer(ali_access),
        json={"refresh": ali_refresh},
        timeout=15,
    )
    check(
        "logout with own valid refresh -> 200/202",
        r.status_code in (200, 202),
        "status=%s body=%s" % (r.status_code, jbody(r)),
    )

    r = requests.post(u("refresh"), json={"refresh": ali_refresh}, timeout=15)
    check(
        "refresh token is dead after logout -> 401",
        r.status_code == 401,
        "status=%s — the token is still alive!" % r.status_code,
    )

    r = requests.post(
        u("logout"),
        headers=bearer(ali_access),
        json={"refresh": ali_refresh},
        timeout=15,
    )
    check(
        "second logout with the same token -> 400",
        r.status_code == 400,
        "status=%s" % r.status_code,
    )

    # Ali's session was consumed by these tests — issue a fresh one for the
    # later sections (in case token_version ever gets enforced on requests).
    _, access, refresh = login("ali@novaworks.example")
    if access:
        tokens["Ali"] = (access, refresh)


# ---------------------------------------------------------------------------
# 5. TEAM DIRECTORY
# ---------------------------------------------------------------------------
def test_team(tokens):
    section("5. TEAM DIRECTORY (FR-TEAM-003, role scoping)")

    r = requests.get(u("team"), headers=bearer(tokens["Admin"][0]), timeout=15)
    admin_list = jbody(r).get("data") or []
    check(
        "admin sees all 10 team members",
        r.status_code == 200 and len(admin_list) == 10,
        "status=%s, got %d users — did the seed command run?"
        % (r.status_code, len(admin_list)),
    )

    r = requests.get(u("team"), headers=bearer(tokens["Ayesha"][0]), timeout=15)
    ayesha_list = jbody(r).get("data") or []
    teams_seen = {str(x.get("team")) for x in ayesha_list}
    check(
        "manager (Ayesha) sees only members of her own team",
        r.status_code == 200 and len(teams_seen) == 1,
        "status=%s, teams seen: %s" % (r.status_code, teams_seen),
    )

    r = requests.get(
        u("team_detail", reference="AG-6"), headers=bearer(tokens["Ali"][0]), timeout=15
    )
    check(
        "agent opens his own reference /team/DEV01 -> 200",
        r.status_code == 200,
        "status=%s" % r.status_code,
    )

    r = requests.get(
        u("team_detail", reference="MA-3"),
        headers=bearer(tokens["Admin"][0]),
        timeout=15,
    )
    check(
        "admin opens /team/PM01 -> 200 (SRS: admin sees everyone)",
        r.status_code == 200,
        "status=%s — known bug: team_detail_view has no ADMIN bypass, so if "
        "the admin has no team it 404s for every member" % r.status_code,
    )

    # Cross-team lookup must be blocked — pick two members from different teams
    by_team = {}
    for member in admin_list:
        by_team.setdefault(str(member.get("team")), []).append(member.get("reference"))
    if len(by_team) >= 2:
        team_a, team_b = list(by_team)[0], list(by_team)[1]
        requester_ref = by_team[team_a][0]
        target_ref = by_team[team_b][0]
        requester = REF_TO_LABEL.get(requester_ref)
        if requester:
            r = requests.get(
                u("team_detail", reference=target_ref),
                headers=bearer(tokens[requester][0]),
                timeout=15,
            )
            check(
                "cross-team lookup %s -> %s is blocked -> 404"
                % (requester_ref, target_ref),
                r.status_code == 404,
                "status=%s — leaked a member of another team!" % r.status_code,
            )
    else:
        print("  [SKIP] cross-team test: everyone is in the same team (or none)")


# ---------------------------------------------------------------------------
# 6. PROJECTS
# ---------------------------------------------------------------------------
def test_projects(tokens):
    """Returns the admin's project list (used by later sections)."""
    section("6. PROJECTS — role-scoped visibility (FR-PROJ-003/004, FR-PERM-001/002)")

    r = requests.get(u("projects"), headers=bearer(tokens["Admin"][0]), timeout=15)
    all_projects = jbody(r).get("data") or []
    if not all_projects:
        print("  [SKIP] no projects in the database — run the seed command first.")
        check(
            "admin can list projects", r.status_code == 200, "status=%s" % r.status_code
        )
        return []

    check(
        "admin lists all projects (%d found, SRS expects 3)" % len(all_projects),
        r.status_code == 200 and len(all_projects) == 3,
        "status=%s, projects=%s"
        % (r.status_code, [p.get("name") for p in all_projects]),
    )

    own_ids = {}
    for label in ("Ayesha", "Bilal", "Hina"):
        expected = [
            p
            for p in all_projects
            if label.lower() in str(p.get("manager", "")).lower()
        ]
        r = requests.get(u("projects"), headers=bearer(tokens[label][0]), timeout=15)
        mine = jbody(r).get("data") or []
        check(
            "%s (manager) sees ONLY her own projects" % label,
            r.status_code == 200 and len(mine) == len(expected) and len(mine) > 0,
            "expected %s, got %s (status=%s)"
            % (
                [p.get("name") for p in expected],
                [p.get("name") for p in mine],
                r.status_code,
            ),
        )
        own_ids[label] = {p.get("id") for p in mine}

        if own_ids[label]:
            own_pk = sorted(own_ids[label])[0]
            r = requests.get(
                u("project_detail", pk=own_pk),
                headers=bearer(tokens[label][0]),
                timeout=15,
            )
            check(
                "%s opens her OWN project detail (id=%s) -> 200" % (label, own_pk),
                r.status_code == 200,
                "status=%s" % r.status_code,
            )

    # Admin detail (SRS: admin sees everything)
    r = requests.get(
        u("project_detail", pk=all_projects[0].get("id")),
        headers=bearer(tokens["Admin"][0]),
        timeout=15,
    )
    check(
        "admin opens a project detail -> 200 (SRS: admin sees all)",
        r.status_code == 200,
        "status=%s — known bug: project_detail_view rejects everyone who is "
        "not the manager, including ADMIN" % r.status_code,
    )

    # Managers cannot open each other's projects
    for label in ("Ayesha", "Bilal", "Hina"):
        others = [
            p for p in all_projects if p.get("id") not in own_ids.get(label, set())
        ]
        if others:
            other_pk = others[0].get("id")
            r = requests.get(
                u("project_detail", pk=other_pk),
                headers=bearer(tokens[label][0]),
                timeout=15,
            )
            check(
                "%s cannot open another manager's project (id=%s) -> 404/403"
                % (label, other_pk),
                r.status_code in (403, 404),
                "status=%s — AUTHORIZATION LEAK" % r.status_code,
            )

    # Agents are rejected entirely
    r = requests.get(u("projects"), headers=bearer(tokens["Ali"][0]), timeout=15)
    check(
        "agent listing /projects/ -> 403",
        r.status_code == 403,
        "status=%s" % r.status_code,
    )
    r = requests.get(
        u("project_detail", pk=all_projects[0].get("id")),
        headers=bearer(tokens["Ali"][0]),
        timeout=15,
    )
    check(
        "agent opening a project detail -> 403",
        r.status_code == 403,
        "status=%s" % r.status_code,
    )

    return all_projects


# ---------------------------------------------------------------------------
# 7. TASKS
# ---------------------------------------------------------------------------
def test_tasks(tokens):
    section("7. TASKS — role-scoped visibility (FR-TASK-005/006, FR-PERM-003/005)")

    # 7.1 admin
    r = requests.get(u("tasks"), headers=bearer(tokens["Admin"][0]), timeout=15)
    body = jbody(r)
    admin_tasks = body.get("data") if isinstance(body.get("data"), list) else []
    check(
        "admin lists all tasks (%d found, SRS expects 12)" % len(admin_tasks),
        r.status_code == 200 and isinstance(body.get("data"), list),
        "status=%s — hint: if this 500s, tasks_view is missing many=True "
        "on the serializer" % r.status_code,
    )

    # 7.2 manager (Bilal) — only tasks of his own projects
    r = requests.get(u("tasks"), headers=bearer(tokens["Bilal"][0]), timeout=15)
    if r.status_code == 500:
        check(
            "manager lists tasks of his own projects only",
            False,
            "HTTP 500 — known bug: tasks_view compares role == 'Manager' "
            "(title case) but roles are 'MANAGER', so `data` is never assigned",
        )
    else:
        r2 = requests.get(u("projects"), headers=bearer(tokens["Bilal"][0]), timeout=15)
        own_names = {str(p.get("name")) for p in (jbody(r2).get("data") or [])}
        tasks = jbody(r).get("data") or []
        leaked = [
            t.get("title") for t in tasks if str(t.get("project")) not in own_names
        ]
        check(
            "manager (Bilal) sees only tasks of his own projects",
            r.status_code == 200 and not leaked,
            "status=%s, leaked tasks: %s" % (r.status_code, leaked),
        )

    # 7.3 agent cannot use the admin/manager task list
    r = requests.get(u("tasks"), headers=bearer(tokens["Ali"][0]), timeout=15)
    check(
        "agent listing /tasks/ -> 403",
        r.status_code == 403,
        "status=%s" % r.status_code,
    )

    # 7.4 my-tasks (Ali)
    r = requests.get(u("my_tasks"), headers=bearer(tokens["Ali"][0]), timeout=15)
    mine = jbody(r).get("data") or []
    foreign = [
        t.get("title") for t in mine if "ali" not in str(t.get("assignee", "")).lower()
    ]
    check(
        "agent /tasks/my-tasks/ returns only Ali's own tasks",
        r.status_code == 200 and not foreign,
        "status=%s, foreign tasks: %s" % (r.status_code, foreign),
    )
    ali_titles = {str(t.get("title")) for t in mine}

    # 7.5 Hamza — tasks across projects, but only his own
    r = requests.get(u("my_tasks"), headers=bearer(tokens["Hamza"][0]), timeout=15)
    ham = jbody(r).get("data") or []
    foreign = [
        t.get("title") for t in ham if "hamza" not in str(t.get("assignee", "")).lower()
    ]
    check(
        "agent (Hamza) my-tasks shows only Hamza's tasks (across projects)",
        r.status_code == 200 and not foreign,
        "status=%s, foreign tasks: %s" % (r.status_code, foreign),
    )

    # 7.6 manager my-tasks should not crash
    r = requests.get(u("my_tasks"), headers=bearer(tokens["Ayesha"][0]), timeout=15)
    check(
        "manager /tasks/my-tasks/ responds without crashing (FR-TASK-006)",
        r.status_code == 200,
        "status=%s — known bug: my_tasks_view leaves data=None for MANAGER "
        "and then serializes None (500)" % r.status_code,
    )

    # 7.7 ID-guessing — an agent must not read other agents' tasks by ID.
    #     The task list serializer doesn't expose ids, so we probe a range.
    leaked = []
    hits = 0
    for pk in range(1, 25):
        r = requests.get(
            u("task_detail", pk=pk), headers=bearer(tokens["Ali"][0]), timeout=15
        )
        if r.status_code == 200:
            hits += 1
            t = jbody(r).get("data") or {}
            if str(t.get("title")) not in ali_titles:
                leaked.append((pk, t.get("title")))
    check(
        "agent cannot read other agents' tasks by guessing IDs "
        "(probed 1-24, %d visible)" % hits,
        not leaked,
        "LEAKED: %s — known bug: tasks_detail_view only requires "
        "IsAuthenticated, no assignee/manager check" % leaked,
    )


# ---------------------------------------------------------------------------
# 8. PROJECT -> TASKS endpoint
# ---------------------------------------------------------------------------
def test_project_tasks(tokens, all_projects):
    section("8. /projects/{id}/tasks/ (FR-PERM-002 — only the owning manager)")

    if not all_projects:
        print("  [SKIP] no projects seeded")
        return

    pk = all_projects[0].get("id")
    r = requests.get(
        u("project_tasks", pk=pk), headers=bearer(tokens["Admin"][0]), timeout=15
    )
    check(
        "admin gets the task list of a project",
        r.status_code == 200,
        "status=%s — known bug: project_tasks_view serializes Task objects "
        "with ProjectSerializer and no many=True" % r.status_code,
    )

    bilal_ids = {
        p.get("id")
        for p in all_projects
        if "bilal" in str(p.get("manager", "")).lower()
    }
    not_bilal = [p for p in all_projects if p.get("id") not in bilal_ids]
    if not_bilal:
        other_pk = not_bilal[0].get("id")
        r = requests.get(
            u("project_tasks", pk=other_pk),
            headers=bearer(tokens["Bilal"][0]),
            timeout=15,
        )
        check(
            "Bilal cannot read tasks of a project he does NOT manage "
            "(id=%s) -> 403/404" % other_pk,
            r.status_code in (403, 404),
            "status=%s — AUTHORIZATION LEAK: project_tasks_view has no "
            "manager-ownership check" % r.status_code,
        )

    if bilal_ids:
        own_pk = sorted(bilal_ids)[0]
        r = requests.get(
            u("project_tasks", pk=own_pk),
            headers=bearer(tokens["Bilal"][0]),
            timeout=15,
        )
        check(
            "Bilal reads tasks of his own project (id=%s)" % own_pk,
            r.status_code == 200,
            "status=%s" % r.status_code,
        )


# ---------------------------------------------------------------------------
# 9. REGISTRATION GUARD
# ---------------------------------------------------------------------------
def test_register_guard(tokens):
    section("9. REGISTRATION IS NOT PUBLIC (FR-AUTH-007 — admin-only endpoint)")

    bad_payload = {
        "password": "abcdef"
    }  # email missing -> guaranteed 400, nothing created

    r = requests.post(u("register"), json=bad_payload, timeout=15)
    check(
        "register without a token -> 401",
        r.status_code == 401,
        "status=%s" % r.status_code,
    )

    r = requests.post(
        u("register"), headers=bearer(tokens["Ali"][0]), json=bad_payload, timeout=15
    )
    check(
        "register as an agent -> 403", r.status_code == 403, "status=%s" % r.status_code
    )

    r = requests.post(
        u("register"), headers=bearer(tokens["Admin"][0]), json=bad_payload, timeout=15
    )
    check(
        "register as admin with invalid data -> 400 (nothing gets created)",
        r.status_code == 400,
        "status=%s" % r.status_code,
    )


# ---------------------------------------------------------------------------
# Summary & main
# ---------------------------------------------------------------------------
def summary():
    section("SUMMARY")
    total = PASSED + FAILED
    print("  %d / %d checks passed" % (PASSED, total))
    if FAILED:
        print()
        print("  Failed checks:")
        for name, hint in FAILURES:
            print("   * " + name)
            if hint:
                print("       -> " + hint)
        print()
        print("  Every FAIL is either a backend bug (see PROJECT_GUIDE.md")
        print("  section 7) or a wrong URL prefix in this script's CONFIG.")
    else:
        print("  Everything works. Ship it.")


def main():
    global HOST, URLS
    if len(sys.argv) > 1:
        HOST = sys.argv[1].rstrip("/")
        URLS = build_urls(HOST)

    print("=" * 74)
    print(" AI PROJECT MANAGER (Infinity Hack '26) - BACKEND SMOKE TEST")
    print(" Target: " + HOST)
    print(" Docs:   PROJECT_GUIDE.md + SRS (requirement ids shown per check)")
    print("=" * 74)

    try:
        requests.get(u("profile"), timeout=5)
    except requests.exceptions.ConnectionError:
        print(
            "\nCannot reach the server. Start it first:\n"
            "    python manage.py runserver\n"
        )
        sys.exit(2)

    tokens = {}
    test_login_all_users(tokens)
    if not any(access for access, _ in tokens.values()):
        print("\nNobody could log in — is the seed data loaded? Also check that")
        print("this script's CONFIG paths match your config/urls.py prefixes.")
        sys.exit(2)

    test_bad_credentials()
    test_profile(tokens)
    test_refresh_and_logout(tokens)
    test_team(tokens)
    all_projects = test_projects(tokens)
    test_tasks(tokens)
    test_project_tasks(tokens, all_projects)
    test_register_guard(tokens)

    summary()
    sys.exit(0 if FAILED == 0 else 1)


if __name__ == "__main__":
    main()
