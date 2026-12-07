-- =============================================================
-- Cookie Cats A/B Test | 04_analysis.sql
-- 核心分析：分组留存 / 绝对差与相对提升 / Wilson 95% CI / 分桶 / SRM
-- 运行：mysql -u root -p -t < sql/analysis.sql
-- 口径：retention_1 / retention_7 的 'True' 记为 1，其余记为 0
-- =============================================================

USE ab_test;

-- A1. 两组留存率（D1 / D7） --------------------------------------
SELECT
    version,
    COUNT(*)                                              AS n,
    SUM(retention_1 = 'True')                             AS d1_users,
    ROUND(SUM(retention_1 = 'True') / COUNT(*) * 100, 2)  AS d1_pct,
    SUM(retention_7 = 'True')                             AS d7_users,
    ROUND(SUM(retention_7 = 'True') / COUNT(*) * 100, 2)  AS d7_pct
FROM cookie_cats
GROUP BY version
ORDER BY version;

-- A2. 绝对差（pp）与相对提升（gate_30 相对 gate_40） ---------------
WITH g AS (
    SELECT
        version,
        COUNT(*)                 AS n,
        AVG(retention_1 = 'True') AS d1,
        AVG(retention_7 = 'True') AS d7
    FROM cookie_cats
    GROUP BY version
)
SELECT
    ROUND((MAX(CASE WHEN version = 'gate_30' THEN d1 END)
         - MAX(CASE WHEN version = 'gate_40' THEN d1 END)) * 100, 2) AS d1_diff_pp,
    ROUND((MAX(CASE WHEN version = 'gate_30' THEN d1 END)
         / MAX(CASE WHEN version = 'gate_40' THEN d1 END) - 1) * 100, 2) AS d1_rel_lift_pct,
    ROUND((MAX(CASE WHEN version = 'gate_30' THEN d7 END)
         - MAX(CASE WHEN version = 'gate_40' THEN d7 END)) * 100, 2) AS d7_diff_pp,
    ROUND((MAX(CASE WHEN version = 'gate_30' THEN d7 END)
         / MAX(CASE WHEN version = 'gate_40' THEN d7 END) - 1) * 100, 2) AS d7_rel_lift_pct
FROM g;

-- A3. 各组 Wilson 95% 置信区间（z = 1.959964） ---------------------
WITH g AS (
    SELECT
        version,
        COUNT(*)                  AS n,
        AVG(retention_1 = 'True') AS p1,
        AVG(retention_7 = 'True') AS p7
    FROM cookie_cats
    GROUP BY version
)
SELECT
    version,
    n,
    ROUND(p1 * 100, 2) AS d1_pct,
    ROUND((p1 + 1.959964 * 1.959964 / (2 * n)
        - 1.959964 * SQRT((p1 * (1 - p1) + 1.959964 * 1.959964 / (4 * n)) / n))
        / (1 + 1.959964 * 1.959964 / n) * 100, 2) AS d1_ci_low,
    ROUND((p1 + 1.959964 * 1.959964 / (2 * n)
        + 1.959964 * SQRT((p1 * (1 - p1) + 1.959964 * 1.959964 / (4 * n)) / n))
        / (1 + 1.959964 * 1.959964 / n) * 100, 2) AS d1_ci_high,
    ROUND(p7 * 100, 2) AS d7_pct,
    ROUND((p7 + 1.959964 * 1.959964 / (2 * n)
        - 1.959964 * SQRT((p7 * (1 - p7) + 1.959964 * 1.959964 / (4 * n)) / n))
        / (1 + 1.959964 * 1.959964 / n) * 100, 2) AS d7_ci_low,
    ROUND((p7 + 1.959964 * 1.959964 / (2 * n)
        + 1.959964 * SQRT((p7 * (1 - p7) + 1.959964 * 1.959964 / (4 * n)) / n))
        / (1 + 1.959964 * 1.959964 / n) * 100, 2) AS d7_ci_high
FROM g
ORDER BY version;

-- A4. 分桶留存（0 / 1-10 / 11-50 / 51-100 / 100+） ----------------
WITH b AS (
    SELECT
        CASE
            WHEN sum_gamerounds = 0                    THEN '0'
            WHEN sum_gamerounds BETWEEN 1 AND 10       THEN '1-10'
            WHEN sum_gamerounds BETWEEN 11 AND 50      THEN '11-50'
            WHEN sum_gamerounds BETWEEN 51 AND 100     THEN '51-100'
            ELSE '100+'
        END AS bucket,
        version,
        retention_1 = 'True' AS d1,
        retention_7 = 'True' AS d7
    FROM cookie_cats
)
SELECT
    bucket,
    SUM(version = 'gate_30')                                   AS n_30,
    SUM(version = 'gate_40')                                   AS n_40,
    ROUND(AVG(CASE WHEN version = 'gate_30' THEN d1 END) * 100, 2) AS d1_30_pct,
    ROUND(AVG(CASE WHEN version = 'gate_40' THEN d1 END) * 100, 2) AS d1_40_pct,
    ROUND((AVG(CASE WHEN version = 'gate_30' THEN d1 END)
         - AVG(CASE WHEN version = 'gate_40' THEN d1 END)) * 100, 2) AS d1_diff_pp,
    ROUND(AVG(CASE WHEN version = 'gate_30' THEN d7 END) * 100, 2) AS d7_30_pct,
    ROUND(AVG(CASE WHEN version = 'gate_40' THEN d7 END) * 100, 2) AS d7_40_pct,
    ROUND((AVG(CASE WHEN version = 'gate_30' THEN d7 END)
         - AVG(CASE WHEN version = 'gate_40' THEN d7 END)) * 100, 2) AS d7_diff_pp
FROM b
GROUP BY bucket
ORDER BY FIELD(bucket, '0', '1-10', '11-50', '51-100', '100+');

-- A5. 分桶用户结构（各桶占两组的比例） ----------------------------
WITH b AS (
    SELECT
        CASE
            WHEN sum_gamerounds = 0                THEN '0'
            WHEN sum_gamerounds BETWEEN 1 AND 10   THEN '1-10'
            WHEN sum_gamerounds BETWEEN 11 AND 50  THEN '11-50'
            WHEN sum_gamerounds BETWEEN 51 AND 100 THEN '51-100'
            ELSE '100+'
        END AS bucket,
        version
    FROM cookie_cats
)
SELECT
    bucket,
    ROUND(SUM(version = 'gate_30') / (SELECT SUM(version = 'gate_30') FROM cookie_cats) * 100, 2) AS pct_of_gate_30,
    ROUND(SUM(version = 'gate_40') / (SELECT SUM(version = 'gate_40') FROM cookie_cats) * 100, 2) AS pct_of_gate_40
FROM b
GROUP BY bucket
ORDER BY FIELD(bucket, '0', '1-10', '11-50', '51-100', '100+');
