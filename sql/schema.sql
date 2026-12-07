-- =============================================================
-- Cookie Cats A/B Test | 01_schema.sql
-- 用途：建库建表（MySQL 8.0）
-- 运行：mysql -u root -p < sql/schema.sql
-- =============================================================

CREATE DATABASE IF NOT EXISTS ab_test
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE ab_test;

DROP TABLE IF EXISTS cookie_cats;

CREATE TABLE cookie_cats (
    userid          INT          NOT NULL COMMENT '用户 ID（数据中唯一）',
    version         VARCHAR(10)  NOT NULL COMMENT '分组：gate_30（30 关） / gate_40（40 关）',
    sum_gamerounds  INT          NOT NULL COMMENT '实验首 14 天累计游戏局数',
    retention_1     VARCHAR(5)   NOT NULL COMMENT '次日留存：True / False（保留字符串，分析时转 0/1）',
    retention_7     VARCHAR(5)   NOT NULL COMMENT '7 日留存：True / False',
    PRIMARY KEY (userid),
    CONSTRAINT chk_version      CHECK (version IN ('gate_30', 'gate_40')),
    CONSTRAINT chk_retention_1  CHECK (retention_1 IN ('True', 'False')),
    CONSTRAINT chk_retention_7  CHECK (retention_7 IN ('True', 'False')),
    CONSTRAINT chk_rounds       CHECK (sum_gamerounds >= 0)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COMMENT = 'Cookie Cats 门槛位置 A/B 实验用户级明细';
