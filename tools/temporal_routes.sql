-- SPDX-License-Identifier: Apache-2.0
-- Closed, directed fixture. Enumerate physical and remote paths by typed joins.
WITH phases(phase, at_time) AS (VALUES
    ('start', TIMESTAMPTZ '2023-12-12 14:00:00+00'),
    ('change', TIMESTAMPTZ '2023-12-15 14:00:00+00')
), cases(scenario, failed) AS (VALUES
    ('reference', NULL), ('north_off', 'power:north')
), live AS (
    SELECT p.phase, n.id, n.type
    FROM phases p JOIN 'nodes.parquet' n
      ON p.at_time >= n.valid_from AND p.at_time < n.valid_to
    WHERE n.status = 'available'
), edges AS (
    SELECT p.phase, e.id, e.source, e.target, e.relation, e.status
    FROM phases p JOIN 'edges.parquet' e
      ON p.at_time >= e.valid_from AND p.at_time < e.valid_to
    JOIN live u ON u.phase = p.phase AND u.id = e.source
    JOIN live v ON v.phase = p.phase AND v.id = e.target
), frame AS (
    SELECT a.phase, c.scenario, c.failed, a.id AS area, m.mode, d.id AS clinic
    FROM live a JOIN live d USING (phase)
    CROSS JOIN cases c CROSS JOIN (VALUES ('road'), ('digital')) m(mode)
    WHERE a.type = 'area' AND d.type = 'clinic'
), paths AS (
    SELECT a.phase, a.source AS area, 'road' AS mode, b.target AS clinic,
           a.id || '>' || b.id AS path, [a.status, b.status] AS states,
           []::VARCHAR[] AS supplies
    FROM edges a JOIN edges b ON b.phase = a.phase AND b.source = a.target
    WHERE a.relation = 'road_leg' AND b.relation = 'road_leg'
    UNION ALL
    SELECT a.phase, a.source, 'digital', s.target,
           concat_ws('>', a.id, b.id, s.id, t.id, x.id),
           [a.status, b.status, s.status, t.status, x.status], [t.target, x.target]
    FROM edges a JOIN edges b ON b.phase = a.phase AND b.source = a.target
    JOIN edges s ON s.phase = b.phase AND s.source = b.target
    JOIN edges t ON t.phase = a.phase AND t.source = a.target
    JOIN edges x ON x.phase = b.phase AND x.source = b.target
    WHERE a.relation = 'access_link' AND b.relation = 'backhaul' AND s.relation = 'session'
      AND t.relation = 'requires_power' AND x.relation = 'requires_power'
)
SELECT phase, scenario, area, mode, clinic, coalesce(path, '') AS path,
       CASE WHEN path IS NULL THEN 'no_path'
            WHEN 'unavailable' IN states OR failed IN supplies THEN 'blocked'
            WHEN 'suppressed' IN states THEN 'suppressed'
            WHEN 'unknown' IN states THEN 'unknown'
            ELSE 'available' END AS status
FROM frame LEFT JOIN paths USING (phase, area, mode, clinic)
ORDER BY phase, scenario, area, mode, clinic;
