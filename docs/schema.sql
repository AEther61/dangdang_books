-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: dangdang_books
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `auth_group`
--

DROP TABLE IF EXISTS `auth_group`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_group` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `auth_group_permissions`
--

DROP TABLE IF EXISTS `auth_group_permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_group_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `group_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_group_permissions_group_id_permission_id_0cd325b0_uniq` (`group_id`,`permission_id`),
  KEY `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` (`permission_id`),
  CONSTRAINT `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `auth_permission`
--

DROP TABLE IF EXISTS `auth_permission`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_permission` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) NOT NULL,
  `content_type_id` int NOT NULL,
  `codename` varchar(100) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_permission_content_type_id_codename_01ab375a_uniq` (`content_type_id`,`codename`),
  CONSTRAINT `auth_permission_content_type_id_2f476e4b_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=65 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `auth_user`
--

DROP TABLE IF EXISTS `auth_user`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_user` (
  `id` int NOT NULL AUTO_INCREMENT,
  `password` varchar(128) NOT NULL,
  `last_login` datetime(6) DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `username` varchar(150) NOT NULL,
  `first_name` varchar(150) NOT NULL,
  `last_name` varchar(150) NOT NULL,
  `email` varchar(254) NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `auth_user_groups`
--

DROP TABLE IF EXISTS `auth_user_groups`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_user_groups` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `group_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_user_groups_user_id_group_id_94350c0c_uniq` (`user_id`,`group_id`),
  KEY `auth_user_groups_group_id_97559544_fk_auth_group_id` (`group_id`),
  CONSTRAINT `auth_user_groups_group_id_97559544_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`),
  CONSTRAINT `auth_user_groups_user_id_6a12ed8b_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `auth_user_user_permissions`
--

DROP TABLE IF EXISTS `auth_user_user_permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_user_user_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_user_user_permissions_user_id_permission_id_14a6b632_uniq` (`user_id`,`permission_id`),
  KEY `auth_user_user_permi_permission_id_1fbb5f2c_fk_auth_perm` (`permission_id`),
  CONSTRAINT `auth_user_user_permi_permission_id_1fbb5f2c_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `auth_user_user_permissions_user_id_a95ead1b_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `author`
--

DROP TABLE IF EXISTS `author`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `author` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `bio` longtext NOT NULL,
  `created_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=22685 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `book`
--

DROP TABLE IF EXISTS `book`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `book` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `dangdang_id` varchar(32) DEFAULT NULL,
  `title` varchar(200) NOT NULL,
  `subtitle` varchar(200) NOT NULL,
  `isbn` varchar(20) DEFAULT NULL,
  `price` decimal(10,2) DEFAULT NULL,
  `original_price` decimal(10,2) DEFAULT NULL,
  `rating` decimal(3,1) DEFAULT NULL,
  `review_count` int unsigned NOT NULL,
  `publish_date` date DEFAULT NULL,
  `cover_url` varchar(500) NOT NULL,
  `detail_url` varchar(500) NOT NULL,
  `description` longtext NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `publisher_id` bigint DEFAULT NULL,
  `source` varchar(32) NOT NULL,
  `source_count` smallint unsigned NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `dangdang_id` (`dangdang_id`),
  UNIQUE KEY `isbn` (`isbn`),
  KEY `idx_book_title` (`title`),
  KEY `idx_book_publisher` (`publisher_id`),
  KEY `idx_book_price` (`price`),
  KEY `idx_book_publish_date` (`publish_date`),
  KEY `idx_book_source` (`source`),
  KEY `idx_book_rating` (`rating` DESC),
  KEY `idx_book_active_rating` (`is_active`,`rating` DESC,`review_count` DESC),
  KEY `idx_book_active_srccnt_rating` (`is_active`,`source_count`,`rating` DESC),
  KEY `idx_book_active_price_asc` (`is_active`,((`price` is null)),`price`),
  FULLTEXT KEY `ft_book_title` (`title`,`subtitle`) /*!50100 WITH PARSER `ngram` */ ,
  CONSTRAINT `book_publisher_id_ac4b162a_fk_publisher_id` FOREIGN KEY (`publisher_id`) REFERENCES `publisher` (`id`),
  CONSTRAINT `book_chk_1` CHECK ((`review_count` >= 0)),
  CONSTRAINT `book_chk_2` CHECK ((`source_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=24046 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `book_author`
--

DROP TABLE IF EXISTS `book_author`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `book_author` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `author_order` smallint unsigned NOT NULL,
  `author_id` bigint NOT NULL,
  `book_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_book_author` (`book_id`,`author_id`),
  KEY `idx_bookauthor_author` (`author_id`),
  CONSTRAINT `book_author_author_id_325bf96f_fk_author_id` FOREIGN KEY (`author_id`) REFERENCES `author` (`id`),
  CONSTRAINT `book_author_book_id_19a45511_fk_book_id` FOREIGN KEY (`book_id`) REFERENCES `book` (`id`),
  CONSTRAINT `book_author_chk_1` CHECK ((`author_order` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=37429 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `book_category`
--

DROP TABLE IF EXISTS `book_category`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `book_category` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `is_primary` tinyint(1) NOT NULL,
  `book_id` bigint NOT NULL,
  `category_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_book_category` (`book_id`,`category_id`),
  KEY `idx_bookcategory_category` (`category_id`),
  CONSTRAINT `book_category_book_id_0fa5328c_fk_book_id` FOREIGN KEY (`book_id`) REFERENCES `book` (`id`),
  CONSTRAINT `book_category_category_id_8f2e428b_fk_category_id` FOREIGN KEY (`category_id`) REFERENCES `category` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=28911 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `book_source`
--

DROP TABLE IF EXISTS `book_source`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `book_source` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `source` varchar(32) NOT NULL,
  `source_id` varchar(64) NOT NULL,
  `source_url` varchar(500) NOT NULL,
  `price` decimal(10,2) DEFAULT NULL,
  `original_price` decimal(10,2) DEFAULT NULL,
  `rating` decimal(3,1) DEFAULT NULL,
  `review_count` int unsigned NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `book_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_book_source` (`book_id`,`source`),
  KEY `idx_booksource_source` (`source`),
  KEY `idx_booksource_srcid` (`source`,`source_id`),
  KEY `idx_bs_src_book_pr` (`source`,`book_id`,`price`,`rating`),
  CONSTRAINT `book_source_book_id_56ae9490_fk_book_id` FOREIGN KEY (`book_id`) REFERENCES `book` (`id`),
  CONSTRAINT `book_source_chk_1` CHECK ((`review_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=25844 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_book_source_price_insert` AFTER INSERT ON `book_source` FOR EACH ROW BEGIN
    UPDATE book SET source_count = source_count + 1 WHERE id = NEW.book_id;
    IF NEW.price IS NOT NULL THEN
        INSERT INTO price_history (book_id, price, recorded_at, source)
        VALUES (NEW.book_id, NEW.price, COALESCE(NEW.updated_at, NOW(6)), NEW.source);
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_book_source_price_update` AFTER UPDATE ON `book_source` FOR EACH ROW BEGIN
    IF NEW.price IS NOT NULL AND (OLD.price IS NULL OR OLD.price <> NEW.price) THEN
        INSERT INTO price_history (book_id, price, recorded_at, source)
        VALUES (NEW.book_id, NEW.price, COALESCE(NEW.updated_at, NOW(6)), NEW.source);
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_book_source_after_delete` AFTER DELETE ON `book_source` FOR EACH ROW BEGIN
    UPDATE book SET source_count = GREATEST(source_count - 1, 0) WHERE id = OLD.book_id;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `category`
--

DROP TABLE IF EXISTS `category`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `category` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `description` longtext NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `parent_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  KEY `category_parent_id_6d39ea7f_fk_category_id` (`parent_id`),
  CONSTRAINT `category_parent_id_6d39ea7f_fk_category_id` FOREIGN KEY (`parent_id`) REFERENCES `category` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=234 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `crawl_log`
--

DROP TABLE IF EXISTS `crawl_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `crawl_log` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `source` varchar(32) NOT NULL,
  `status` varchar(16) NOT NULL,
  `records_found` int unsigned NOT NULL,
  `records_saved` int unsigned NOT NULL,
  `started_at` datetime(6) NOT NULL,
  `finished_at` datetime(6) DEFAULT NULL,
  `message` longtext NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `crawl_log_chk_1` CHECK ((`records_found` >= 0)),
  CONSTRAINT `crawl_log_chk_2` CHECK ((`records_saved` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `django_admin_log`
--

DROP TABLE IF EXISTS `django_admin_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_admin_log` (
  `id` int NOT NULL AUTO_INCREMENT,
  `action_time` datetime(6) NOT NULL,
  `object_id` longtext,
  `object_repr` varchar(200) NOT NULL,
  `action_flag` smallint unsigned NOT NULL,
  `change_message` longtext NOT NULL,
  `content_type_id` int DEFAULT NULL,
  `user_id` int NOT NULL,
  PRIMARY KEY (`id`),
  KEY `django_admin_log_content_type_id_c4bce8eb_fk_django_co` (`content_type_id`),
  KEY `django_admin_log_user_id_c564eba6_fk_auth_user_id` (`user_id`),
  CONSTRAINT `django_admin_log_content_type_id_c4bce8eb_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`),
  CONSTRAINT `django_admin_log_user_id_c564eba6_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`),
  CONSTRAINT `django_admin_log_chk_1` CHECK ((`action_flag` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `django_content_type`
--

DROP TABLE IF EXISTS `django_content_type`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_content_type` (
  `id` int NOT NULL AUTO_INCREMENT,
  `app_label` varchar(100) NOT NULL,
  `model` varchar(100) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `django_content_type_app_label_model_76bd3d3b_uniq` (`app_label`,`model`)
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `django_migrations`
--

DROP TABLE IF EXISTS `django_migrations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_migrations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `app` varchar(255) NOT NULL,
  `name` varchar(255) NOT NULL,
  `applied` datetime(6) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=27 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `django_session`
--

DROP TABLE IF EXISTS `django_session`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_session` (
  `session_key` varchar(40) NOT NULL,
  `session_data` longtext NOT NULL,
  `expire_date` datetime(6) NOT NULL,
  PRIMARY KEY (`session_key`),
  KEY `django_session_expire_date_a5c62663` (`expire_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `price_history`
--

DROP TABLE IF EXISTS `price_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `price_history` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `price` decimal(10,2) NOT NULL,
  `recorded_at` datetime(6) NOT NULL,
  `source` varchar(32) NOT NULL,
  `book_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_price_book_time` (`book_id`,`recorded_at` DESC),
  CONSTRAINT `price_history_book_id_4fdf2880_fk_book_id` FOREIGN KEY (`book_id`) REFERENCES `book` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=24711 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `publisher`
--

DROP TABLE IF EXISTS `publisher`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `publisher` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `website` varchar(255) NOT NULL,
  `created_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=1204 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `ranking_snapshot`
--

DROP TABLE IF EXISTS `ranking_snapshot`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ranking_snapshot` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `rank_no` int unsigned NOT NULL,
  `snapshot_date` date NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `book_id` bigint NOT NULL,
  `category_id` bigint DEFAULT NULL,
  `source` varchar(32) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_ranking_book_src_cat_date` (`book_id`,`source`,`category_id`,`snapshot_date`),
  KEY `idx_ranking_date_rank` (`snapshot_date`,`rank_no`),
  KEY `idx_ranking_book_date` (`book_id`,`snapshot_date` DESC),
  KEY `ranking_snapshot_category_id_ed280002_fk_category_id` (`category_id`),
  KEY `idx_ranking_src_date_rank` (`source`,`snapshot_date`,`rank_no`),
  KEY `idx_ranking_src_cat_date` (`source`,`category_id`,`snapshot_date`,`rank_no`),
  CONSTRAINT `ranking_snapshot_book_id_655cf178_fk_book_id` FOREIGN KEY (`book_id`) REFERENCES `book` (`id`),
  CONSTRAINT `ranking_snapshot_category_id_ed280002_fk_category_id` FOREIGN KEY (`category_id`) REFERENCES `category` (`id`),
  CONSTRAINT `ranking_snapshot_chk_1` CHECK ((`rank_no` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=29648 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Temporary view structure for view `v_monthly_rank_momentum`
--

DROP TABLE IF EXISTS `v_monthly_rank_momentum`;
/*!50001 DROP VIEW IF EXISTS `v_monthly_rank_momentum`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_monthly_rank_momentum` AS SELECT 
 1 AS `book_id`,
 1 AS `title`,
 1 AS `price`,
 1 AS `rating`,
 1 AS `snapshot_date`,
 1 AS `rank_no`,
 1 AS `prev_rank`,
 1 AS `prev_date`,
 1 AS `rank_change`,
 1 AS `snapshots_on_chart`,
 1 AS `avg_rank`,
 1 AS `best_rank`*/;
SET character_set_client = @saved_cs_client;

--
-- Temporary view structure for view `v_multi_source_comparison`
--

DROP TABLE IF EXISTS `v_multi_source_comparison`;
/*!50001 DROP VIEW IF EXISTS `v_multi_source_comparison`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_multi_source_comparison` AS SELECT 
 1 AS `book_id`,
 1 AS `title`,
 1 AS `primary_source`,
 1 AS `publisher_name`,
 1 AS `source_count`,
 1 AS `dangdang_price`,
 1 AS `douban_price`,
 1 AS `weread_price`,
 1 AS `dangdang_rating`,
 1 AS `douban_rating`,
 1 AS `weread_rating`,
 1 AS `min_price`,
 1 AS `max_price`,
 1 AS `price_spread`,
 1 AS `dangdang_vs_douban_discount`,
 1 AS `paper_vs_ebook_diff`,
 1 AS `min_rating`,
 1 AS `max_rating`,
 1 AS `rating_spread`*/;
SET character_set_client = @saved_cs_client;

--
-- Dumping routines for database 'dangdang_books'
--
/*!50003 DROP PROCEDURE IF EXISTS `sp_sync_book_from_sources` */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
CREATE DEFINER=`root`@`localhost` PROCEDURE `sp_sync_book_from_sources`(IN p_book_id BIGINT)
BEGIN
    DECLARE v_primary_source VARCHAR(32);
    DECLARE v_best_price DECIMAL(10, 2);
    DECLARE v_best_rating DECIMAL(3, 1);
    DECLARE v_max_reviews INT UNSIGNED;

    SELECT source INTO v_primary_source FROM book WHERE id = p_book_id LIMIT 1;

    SELECT
        COALESCE(
            MAX(CASE WHEN source = v_primary_source THEN price END),
            MIN(price)
        ),
        COALESCE(
            MAX(CASE WHEN source = v_primary_source THEN rating END),
            MAX(rating)
        ),
        COALESCE(MAX(review_count), 0)
    INTO v_best_price, v_best_rating, v_max_reviews
    FROM book_source
    WHERE book_id = p_book_id;

    UPDATE book
    SET price = COALESCE(v_best_price, price),
        rating = COALESCE(v_best_rating, rating),
        review_count = GREATEST(review_count, COALESCE(v_max_reviews, 0))
    WHERE id = p_book_id;
END ;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Final view structure for view `v_monthly_rank_momentum`
--

/*!50001 DROP VIEW IF EXISTS `v_monthly_rank_momentum`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_monthly_rank_momentum` AS with `overall_ranks` as (select `rs`.`book_id` AS `book_id`,`b`.`title` AS `title`,`b`.`price` AS `price`,`b`.`rating` AS `rating`,`rs`.`snapshot_date` AS `snapshot_date`,`rs`.`rank_no` AS `rank_no`,lag(`rs`.`rank_no`) OVER (PARTITION BY `rs`.`book_id` ORDER BY `rs`.`snapshot_date` )  AS `prev_rank`,lag(`rs`.`snapshot_date`) OVER (PARTITION BY `rs`.`book_id` ORDER BY `rs`.`snapshot_date` )  AS `prev_date`,count(0) OVER (PARTITION BY `rs`.`book_id` )  AS `snapshots_on_chart`,round(avg(`rs`.`rank_no`) OVER (PARTITION BY `rs`.`book_id` ) ,1) AS `avg_rank`,min(`rs`.`rank_no`) OVER (PARTITION BY `rs`.`book_id` )  AS `best_rank` from (`ranking_snapshot` `rs` join `book` `b` on((`b`.`id` = `rs`.`book_id`))) where ((`rs`.`source` = 'dangdang') and (`b`.`is_active` = 1) and ((`rs`.`category_id` is null) or (`rs`.`category_id` = (select `category`.`id` from `category` where (`category`.`name` = '总榜') limit 1))))) select `overall_ranks`.`book_id` AS `book_id`,`overall_ranks`.`title` AS `title`,`overall_ranks`.`price` AS `price`,`overall_ranks`.`rating` AS `rating`,`overall_ranks`.`snapshot_date` AS `snapshot_date`,`overall_ranks`.`rank_no` AS `rank_no`,`overall_ranks`.`prev_rank` AS `prev_rank`,`overall_ranks`.`prev_date` AS `prev_date`,(case when (`overall_ranks`.`prev_rank` is not null) then (cast(`overall_ranks`.`prev_rank` as signed) - cast(`overall_ranks`.`rank_no` as signed)) else NULL end) AS `rank_change`,`overall_ranks`.`snapshots_on_chart` AS `snapshots_on_chart`,`overall_ranks`.`avg_rank` AS `avg_rank`,`overall_ranks`.`best_rank` AS `best_rank` from `overall_ranks` */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;

--
-- Final view structure for view `v_multi_source_comparison`
--

/*!50001 DROP VIEW IF EXISTS `v_multi_source_comparison`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_multi_source_comparison` AS select `b`.`id` AS `book_id`,`b`.`title` AS `title`,`b`.`source` AS `primary_source`,`p`.`name` AS `publisher_name`,count(distinct `bs`.`source`) AS `source_count`,max((case when (`bs`.`source` = 'dangdang') then `bs`.`price` end)) AS `dangdang_price`,max((case when (`bs`.`source` = 'douban') then `bs`.`price` end)) AS `douban_price`,max((case when (`bs`.`source` = 'weread') then `bs`.`price` end)) AS `weread_price`,max((case when (`bs`.`source` = 'dangdang') then `bs`.`rating` end)) AS `dangdang_rating`,max((case when (`bs`.`source` = 'douban') then `bs`.`rating` end)) AS `douban_rating`,max((case when (`bs`.`source` = 'weread') then `bs`.`rating` end)) AS `weread_rating`,min(`bs`.`price`) AS `min_price`,max(`bs`.`price`) AS `max_price`,(max(`bs`.`price`) - min(`bs`.`price`)) AS `price_spread`,(case when ((max((case when (`bs`.`source` = 'dangdang') then `bs`.`price` end)) is not null) and (max((case when (`bs`.`source` = 'douban') then `bs`.`price` end)) is not null) and (max((case when (`bs`.`source` = 'douban') then `bs`.`price` end)) > 0)) then round(((max((case when (`bs`.`source` = 'dangdang') then `bs`.`price` end)) / max((case when (`bs`.`source` = 'douban') then `bs`.`price` end))) * 10),1) else NULL end) AS `dangdang_vs_douban_discount`,(case when ((max((case when (`bs`.`source` = 'dangdang') then `bs`.`price` end)) is not null) and (max((case when (`bs`.`source` = 'weread') then `bs`.`price` end)) is not null)) then (max((case when (`bs`.`source` = 'dangdang') then `bs`.`price` end)) - max((case when (`bs`.`source` = 'weread') then `bs`.`price` end))) else NULL end) AS `paper_vs_ebook_diff`,min(`bs`.`rating`) AS `min_rating`,max(`bs`.`rating`) AS `max_rating`,(max(`bs`.`rating`) - min(`bs`.`rating`)) AS `rating_spread` from ((`book` `b` join `book_source` `bs` on((`bs`.`book_id` = `b`.`id`))) left join `publisher` `p` on((`p`.`id` = `b`.`publisher_id`))) where ((`b`.`is_active` = 1) and (`b`.`source_count` >= 2)) group by `b`.`id`,`b`.`title`,`b`.`source`,`p`.`name` having (count(distinct `bs`.`source`) >= 2) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-20  3:19:31
