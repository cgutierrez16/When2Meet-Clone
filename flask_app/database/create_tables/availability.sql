CREATE TABLE IF NOT EXISTS `availability` (
    `event_id` INT NOT NULL,
    `user_id`  INT NOT NULL,
    `date`     DATE NOT NULL,
    `time`     TIME NOT NULL,
    `status`   ENUM('available', 'maybe', 'unavailable') NOT NULL,

    PRIMARY KEY (`event_id`, `user_id`, `date`, `time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
