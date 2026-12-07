-- =============================================================
-- Cookie Cats A/B Test | 03_data_quality.sql
-- 数据质量检查：重复 / 空值 / 取值域 / 分布与异常值 / SRM
-- 运行：mysql -u root -p --local-infile=1 -t < sql/data_quality.sql
-- =============================================================

USE ab_test;

-- Q1. 总量、唯一性、空值、取值域 ---------------------------------
SELECT
    COUNT(*)                                   AS total_rows,
    COUNT(DISTINCT userid)                     AS distinct_userid,
    SUM(userid IS NULL)                        AS null_userid,
    SUM(version IS NULL)                       AS null_version,
    SUM(sum_gamerounds IS NULL)                AS null_rounds,
    SUM(retention_1 IS NULL)                   AS null_ret1,
    SUM(retention_7 IS NULL)                   AS null_ret7,
    SUM(version NOT IN ('gate_30','gate_40'))  AS bad_version,
    SUM(sum_gamerounds < 0)                    AS negative_rounds,
    SUM(retention_1 NOT IN ('True','False'))   AS bad_ret1,
    SUM(retention_7 NOT IN ('True','False'))   AS bad_ret7
FROM cookie_cats;

-- Q2. 重复 userid（应为空结果） -----------------------------------
SELECT userid, COUNT(*) AS cnt
FROM cookie_cats
GROUP BY userid
HAVING COUNT(*) > 1;

-- Q3. 两组样本量与占比 -------------------------------------------
SELECT
    version,
    COUNT(*)                                       AS n,
    ROUND(COUNT(*) / (SELECT COUNT(*) FROM cookie_cats) * 100, 2) AS pct
FROM cookie_cats
GROUP BY version
ORDER BY version;

-- Q4. sum_gamerounds 分布概况（含分位数） --------------------------
WITH ranked AS (
    SELECT sum_gamerounds,
           PERCENT_RANK() OVER (ORDER BY sum_gamerounds) AS pr
    FROM cookie_cats
)
SELECT
    MIN(sum_gamerounds)                                AS min_rounds,
    MAX(sum_gamerounds)                                AS max_rounds,
    ROUND(AVG(sum_gamerounds), 2)                      AS avg_rounds,
    SUM(sum_gamerounds = 0)                            AS zero_round_users,
    SUM(sum_gamerounds > 100)                          AS users_over_100,
    MIN(CASE WHEN pr >= 0.50 THEN sum_gamerounds END)  AS p50,
    MIN(CASE WHEN pr >= 0.90 THEN sum_gamerounds END)  AS p90,
    MIN(CASE WHEN pr >= 0.99 THEN sum_gamerounds END)  AS p99,
    MIN(CASE WHEN pr >= 0.999 THEN sum_gamerounds END) AS p999
FROM ranked;

-- Q5. 局数最大的 10 名用户（定位异常值） --------------------------
SELECT userid, version, sum_gamerounds, retention_1, retention_7
FROM cookie_cats
ORDER BY sum_gamerounds DESC
LIMIT 10;

-- Q6. 最大异常值的影响：含 / 不含该用户的留存率 -------------------
SELECT
    'with_outlier' AS scope,
    ROUND(AVG(sum_gamerounds), 2) AS avg_rounds,
    ROUND(AVG(retention_1 = 'True') * 100, 2) AS d1_pct,
    ROUND(AVG(retention_7 = 'True') * 100, 2) AS d7_pct
FROM cookie_cats
UNION ALL
SELECT
    'drop_top1' AS scope,
    ROUND(AVG(sum_gamerounds), 2),
    ROUND(AVG(retention_1 = 'True') * 100, 2),
    ROUND(AVG(retention_7 = 'True') * 100, 2)
FROM cookie_cats
WHERE userid <> (SELECT userid FROM cookie_cats ORDER BY sum_gamerounds DESC LIMIT 1);

-- Q7. SRM（样本比例失衡）卡方检验 --------------------------------
-- H0：两组真实分配比例 = 50/50；df = 1
-- 判据：chi2 > 3.841（α=0.05）、> 6.635（α=0.01）
WITH s AS (
    SELECT
        SUM(version = 'gate_30') AS n1,
        SUM(version = 'gate_40') AS n2,
        COUNT(*)                 AS n
    FROM cookie_cats
)
SELECT
    n1,
    n2,
    ROUND(n1 / n * 100, 2) AS gate_30_pct,
    ROUND(n2 / n * 100, 2) AS gate_40_pct,
    ROUND((n1 - n / 2) * (n1 - n / 2) / (n / 2)
        + (n2 - n / 2) * (n2 - n / 2) / (n / 2), 3) AS chi2,
    CASE
        WHEN (n1 - n / 2) * (n1 - n / 2) / (n / 2)
           + (n2 - n / 2) * (n2 - n / 2) / (n / 2) > 6.635 THEN 'p < 0.01 有 SRM'
        WHEN (n1 - n / 2) * (n1 - n / 2) / (n / 2)
           + (n2 - n / 2) * (n2 - n / 2) / (n / 2) > 3.841 THEN 'p < 0.05 有 SRM'
        ELSE '未见 SRM'
    END AS srm_flag
FROM s;
