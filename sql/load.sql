-- =============================================================
-- Cookie Cats A/B Test | 02_load.sql
-- 用途：导入 data/cookie_cats.csv（90,189 行 + 表头）
-- 前置：
--   1) 服务端开启 LOAD DATA LOCAL：SET GLOBAL local_infile = 1;
--   2) 客户端连接时加 --local-infile=1
-- 运行（在项目根目录）：
--   mysql -u root -p --local-infile=1 < sql/load.sql
-- 说明：INFILE 用相对路径，相对的是 mysql 客户端的当前工作目录。
-- =============================================================

USE ab_test;

TRUNCATE TABLE cookie_cats;

LOAD DATA LOCAL INFILE 'data/cookie_cats.csv'
INTO TABLE cookie_cats
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
       OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(userid, version, sum_gamerounds, retention_1, retention_7);

-- 导入校验：应为 90189 / 44700 / 45489
SELECT COUNT(*) AS total_rows,
       SUM(version = 'gate_30') AS gate_30_rows,
       SUM(version = 'gate_40') AS gate_40_rows
FROM cookie_cats;
