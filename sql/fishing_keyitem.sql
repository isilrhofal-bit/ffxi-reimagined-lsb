-- MySQL dump 10.16  Distrib 10.1.38-MariaDB, for Win32 (AMD64)
--
-- Host: localhost    Database: dspdb
-- ------------------------------------------------------
-- Server version    10.1.38-MariaDB

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
--
-- Table structure for table `fishing_keyitem`
--
-- Key items that bite like a fish while a quest offers them (onFishingCheck returns
-- { keyItem = ... }). The minigame columns are those of fishing_fish. Retail evidence:
-- tools/mogsafe/changes/fishing_keyitems_1217.
--

DROP TABLE IF EXISTS `fishing_keyitem`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `fishing_keyitem` (
  `keyitem` smallint(5) unsigned NOT NULL,
  `name` varchar(64) NOT NULL,
  `zoneid` smallint(5) unsigned NOT NULL,
  `areaid` tinyint(3) unsigned NOT NULL,
  `baitid` smallint(5) unsigned NOT NULL,
  `size_type` tinyint(1) unsigned NOT NULL DEFAULT '0',
  `skill_level` tinyint(3) unsigned NOT NULL,
  `difficulty` tinyint(3) unsigned NOT NULL,
  `base_delay` tinyint(2) unsigned NOT NULL,
  `base_move` tinyint(2) unsigned NOT NULL,
  PRIMARY KEY (`keyitem`,`zoneid`,`areaid`,`baitid`)
) ENGINE=Aria TRANSACTIONAL=0 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fishing_keyitem`
--

LOCK TABLES `fishing_keyitem` WRITE;
/*!40000 ALTER TABLE `fishing_keyitem` DISABLE KEYS */;
-- Songbirds in a Snowstorm, Goliath Worm (17010). Small: retail sends the small-fish hook message.
-- skill_level from the stamina, difficulty from the arrow damage, delay and move less the Willow
-- Fishing Rod's small bonuses (2 and 1). Scutum Crab's delay and move reached the cap of 15, so
-- 13 and 14 are the least that fit.
INSERT INTO `fishing_keyitem` VALUES (1181,'Lance Fish',136,2,17010,0,8,30,3,9);
INSERT INTO `fishing_keyitem` VALUES (1182,'Paladin Lobster',136,1,17010,0,44,30,8,6);
INSERT INTO `fishing_keyitem` VALUES (1183,'Scutum Crab',136,3,17010,0,84,25,13,14);
/*!40000 ALTER TABLE `fishing_keyitem` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;
