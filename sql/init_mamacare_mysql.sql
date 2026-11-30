-- =============================================================================
-- BASE DE DONNÉES MYSQL : MAMACARE IA (SANTÉ MATERNELLE & PÉDIATRIE)
-- Schéma relationnel + Données de démonstration réalistes (Ziguinchor / Sénégal)
-- =============================================================================

CREATE DATABASE IF NOT EXISTS `mamacare_db`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `mamacare_db`;

CREATE TABLE IF NOT EXISTS `child_profiles` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `pseudonyme` VARCHAR(100) NOT NULL,
    `sexe` ENUM('garcon', 'fille') NOT NULL,
    `date_naissance` DATE NOT NULL,
    `notes` TEXT,
    `created_at` VARCHAR(32) NOT NULL,
    `updated_at` VARCHAR(32) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `vaccinations` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `child_id` INT NOT NULL,
    `vaccine_key` VARCHAR(255) NOT NULL,
    `etape` VARCHAR(120) NOT NULL,
    `vaccin_nom` VARCHAR(150) NOT NULL,
    `date_administration` DATE NOT NULL,
    `notes` TEXT,
    UNIQUE KEY `uq_child_vaccine` (`child_id`, `vaccine_key`),
    CONSTRAINT `fk_vax_child` FOREIGN KEY (`child_id`) REFERENCES `child_profiles`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `growth_measurements` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `child_id` INT NOT NULL,
    `date_mesure` DATE NOT NULL,
    `age_mois` DOUBLE NOT NULL,
    `poids_kg` DOUBLE NOT NULL,
    `taille_cm` DOUBLE NULL,
    `notes` TEXT,
    `created_at` VARCHAR(32) NOT NULL,
    CONSTRAINT `fk_growth_child` FOREIGN KEY (`child_id`) REFERENCES `child_profiles`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `triage_history` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `child_id` INT NULL,
    `date_evaluation` VARCHAR(32) NOT NULL,
    `age_mois` INT NOT NULL,
    `duree_jours` INT NOT NULL,
    `niveau_alerte` VARCHAR(20) NOT NULL,
    `signes_json` TEXT NOT NULL,
    `resume` VARCHAR(255) NOT NULL,
    CONSTRAINT `fk_triage_child` FOREIGN KEY (`child_id`) REFERENCES `child_profiles`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- DONNÉES DE DÉMONSTRATION (3 PROFILS ENFANTS + SUIVI COMPLET)
-- =============================================================================

INSERT INTO `child_profiles` (`id`, `pseudonyme`, `sexe`, `date_naissance`, `notes`, `created_at`, `updated_at`) VALUES
(1, 'Awa Diallo', 'fille', DATE_SUB(CURDATE(), INTERVAL 9 MONTH), 'Suivi régulier au Centre de Santé Silence', NOW(), NOW()),
(2, 'Moussa Diatta', 'garcon', DATE_SUB(CURDATE(), INTERVAL 16 MONTH), 'Suivi au Poste de Santé de Néma', NOW(), NOW()),
(3, 'Fatou Sagna', 'fille', DATE_SUB(CURDATE(), INTERVAL 4 MONTH), 'Allaitement maternel exclusif en cours', NOW(), NOW())
ON DUPLICATE KEY UPDATE `pseudonyme` = VALUES(`pseudonyme`);

-- Vaccins PEV pour Awa (9 mois : Naissance + 6 sem + 10 sem + 14 sem validés, 9 mois à faire)
INSERT IGNORE INTO `vaccinations` (`child_id`, `vaccine_key`, `etape`, `vaccin_nom`, `date_administration`, `notes`) VALUES
(1, 'Naissance (J0 à J14)_BCG', 'Naissance (J0 à J14)', 'BCG', DATE_SUB(CURDATE(), INTERVAL 270 DAY), 'Administré à la maternité'),
(1, 'Naissance (J0 à J14)_VPO 0', 'Naissance (J0 à J14)', 'VPO 0', DATE_SUB(CURDATE(), INTERVAL 270 DAY), 'Administré à la maternité'),
(1, 'Naissance (J0 à J14)_Hépatite B (dose naissance)', 'Naissance (J0 à J14)', 'Hépatite B (dose naissance)', DATE_SUB(CURDATE(), INTERVAL 270 DAY), 'Administré à la maternité'),
(1, '6 semaines (1 mois et demi)_Pentavalent 1 (DTC-HepB-Hib 1)', '6 semaines (1 mois et demi)', 'Pentavalent 1 (DTC-HepB-Hib 1)', DATE_SUB(CURDATE(), INTERVAL 228 DAY), 'Poste de santé'),
(1, '6 semaines (1 mois et demi)_VPO 1', '6 semaines (1 mois et demi)', 'VPO 1', DATE_SUB(CURDATE(), INTERVAL 228 DAY), 'Poste de santé'),
(1, '6 semaines (1 mois et demi)_Pneumo 1', '6 semaines (1 mois et demi)', 'Pneumo 1', DATE_SUB(CURDATE(), INTERVAL 228 DAY), 'Poste de santé'),
(1, '6 semaines (1 mois et demi)_Rotavirus 1', '6 semaines (1 mois et demi)', 'Rotavirus 1', DATE_SUB(CURDATE(), INTERVAL 228 DAY), 'Poste de santé'),
(1, '10 semaines (2 mois et demi)_Pentavalent 2 (DTC-HepB-Hib 2)', '10 semaines (2 mois et demi)', 'Pentavalent 2 (DTC-HepB-Hib 2)', DATE_SUB(CURDATE(), INTERVAL 198 DAY), 'Poste de santé'),
(1, '10 semaines (2 mois et demi)_VPO 2', '10 semaines (2 mois et demi)', 'VPO 2', DATE_SUB(CURDATE(), INTERVAL 198 DAY), 'Poste de santé'),
(1, '10 semaines (2 mois et demi)_Pneumo 2', '10 semaines (2 mois et demi)', 'Pneumo 2', DATE_SUB(CURDATE(), INTERVAL 198 DAY), 'Poste de santé'),
(1, '10 semaines (2 mois et demi)_Rotavirus 2', '10 semaines (2 mois et demi)', 'Rotavirus 2', DATE_SUB(CURDATE(), INTERVAL 198 DAY), 'Poste de santé'),

-- Vaccins PEV pour Moussa (16 mois : calendrier presque complet)
(2, 'Naissance (J0 à J14)_BCG', 'Naissance (J0 à J14)', 'BCG', DATE_SUB(CURDATE(), INTERVAL 480 DAY), 'OK'),
(2, 'Naissance (J0 à J14)_VPO 0', 'Naissance (J0 à J14)', 'VPO 0', DATE_SUB(CURDATE(), INTERVAL 480 DAY), 'OK'),
(2, 'Naissance (J0 à J14)_Hépatite B (dose naissance)', 'Naissance (J0 à J14)', 'Hépatite B (dose naissance)', DATE_SUB(CURDATE(), INTERVAL 480 DAY), 'OK'),
(2, '9 mois_Rougeole - Rubéole 1 (RR1)', '9 mois', 'Rougeole - Rubéole 1 (RR1)', DATE_SUB(CURDATE(), INTERVAL 210 DAY), 'OK'),
(2, '9 mois_VAA (Fièvre Jaune)', '9 mois', 'VAA (Fièvre Jaune)', DATE_SUB(CURDATE(), INTERVAL 210 DAY), 'OK'),

-- Vaccins PEV pour Fatou (4 mois : Naissance + 6 semaines faits)
(3, 'Naissance (J0 à J14)_BCG', 'Naissance (J0 à J14)', 'BCG', DATE_SUB(CURDATE(), INTERVAL 120 DAY), 'OK'),
(3, 'Naissance (J0 à J14)_VPO 0', 'Naissance (J0 à J14)', 'VPO 0', DATE_SUB(CURDATE(), INTERVAL 120 DAY), 'OK'),
(3, 'Naissance (J0 à J14)_Hépatite B (dose naissance)', 'Naissance (J0 à J14)', 'Hépatite B (dose naissance)', DATE_SUB(CURDATE(), INTERVAL 120 DAY), 'OK');

-- Historique des mesures de croissance (Poids + Taille) pour tracer les courbes OMS
INSERT INTO `growth_measurements` (`child_id`, `date_mesure`, `age_mois`, `poids_kg`, `taille_cm`, `notes`, `created_at`) VALUES
(1, DATE_SUB(CURDATE(), INTERVAL 6 MONTH), 3.0, 5.7, 59.5, 'Bonne prise de poids (allaitement exclusif)', NOW()),
(1, DATE_SUB(CURDATE(), INTERVAL 3 MONTH), 6.0, 7.2, 65.5, 'Début diversification rouye enrichi', NOW()),
(1, DATE_SUB(CURDATE(), INTERVAL 1 MONTH), 8.0, 7.9, 68.5, 'Croissance harmonieuse', NOW()),
(1, CURDATE(), 9.0, 8.3, 70.0, 'Visite de suivi mensuel', NOW()),

(2, DATE_SUB(CURDATE(), INTERVAL 10 MONTH), 6.0, 7.8, 67.0, 'Bonne courbe OMS', NOW()),
(2, DATE_SUB(CURDATE(), INTERVAL 4 MONTH), 12.0, 9.5, 75.5, 'Repas familial adapté', NOW()),
(2, CURDATE(), 16.0, 10.4, 79.5, 'Croissance régulière', NOW()),

(3, DATE_SUB(CURDATE(), INTERVAL 3 MONTH), 1.0, 4.1, 53.5, 'Première pesée post-natale', NOW()),
(3, CURDATE(), 4.0, 6.3, 62.0, 'Allaitement maternel exclusif parfait', NOW());

-- Historique facultatif de triage
INSERT INTO `triage_history` (`child_id`, `date_evaluation`, `age_mois`, `duree_jours`, `niveau_alerte`, `signes_json`, `resume`) VALUES
(1, NOW(), 9, 1, 'VERT', '["Toux légère ou nez qui coule, sans difficulté respiratoire"]', '🟢 ZONE VERTE — AUCUN SIGNE URGENT IDENTIFIÉ'),
(2, NOW(), 16, 2, 'JAUNE', '["Corps chaud ou fièvre"]', '🟡 ALERTE JAUNE — AVIS MÉDICAL RECOMMANDÉ');
