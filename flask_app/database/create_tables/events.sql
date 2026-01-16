CREATE TABLE IF NOT EXISTS `events` (
    `event_id`        INT NOT NULL AUTO_INCREMENT,
    `name`            VARCHAR(200) NOT NULL,
    `creator_id`      INT NOT NULL,
    `start_date`      DATE NOT NULL,
    `end_date`        DATE NOT NULL,
    `start_time`      TIME NOT NULL,
    `end_time`        TIME NOT NULL,
    PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
