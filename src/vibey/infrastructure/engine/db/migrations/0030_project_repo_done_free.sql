-- What an engine's last failed login check said, so a job that cannot be placed can give the
-- A finished project lets its checkout go.
--
-- 0021 freed only an abandoned one, so `vibey new` in a checkout whose project was `done`
-- failed and told the operator to abandon finished work. `done` can still be reopened for
-- deployment; the index refuses that while another project holds the checkout.
--
-- Forward-only and safe on any existing data: the new index is strictly weaker than the
-- one it replaces. The ORM declares the same predicate (`project_orm.py`).
DROP INDEX project_repo_live_uniq;
CREATE UNIQUE INDEX project_repo_live_uniq ON project (repo_path)
    WHERE phase NOT IN ('abandoned', 'done');
