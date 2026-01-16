CREATE TABLE IF NOT EXISTS `event_participants` (
    `event_id` INT NOT NULL,
    `user_id`  INT,
    `email`    VARCHAR(100) NOT NULL,
    PRIMARY KEY (`event_id`, `email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
