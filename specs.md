# Spécification d'un programme de gestion de projets de jumeaux numériques fondé sur l'AAS

## 1. Objectif

Le projet consiste à développer un programme console compilé permettant de créer, charger, consulter, modifier et sauvegarder des projets de jumeaux numériques représentés à travers le standard Asset Administration Shell (AAS).

Le programme est nommé `aas-cli`.

Il est développé en C++17 et utilise le métamodèle Asset Administration Shell 3.1.2.

Le programme utilise la bibliothèque Eclipse AAS Core 3.1 C++ pour la manipulation du modèle AAS natif.

Le programme doit pouvoir être exécuté :

* directement depuis un terminal ;
* comme processus enfant depuis une autre application, notamment un serveur C#.

Toutes les communications avec le programme utilisent un protocole JSONL :

* une requête JSON par ligne en entrée ;
* une réponse JSON par ligne en sortie.

Le programme fonctionne exclusivement comme un processus persistant.

Il n'existe aucun mode d'exécution unitaire.

Le programme n'a pas vocation à devenir un éditeur générique du métamodèle AAS.

Il fournit une abstraction métier simplifiée permettant :

* la création et la gestion de projets de jumeaux numériques ;
* la création et la gestion de scènes ;
* le référencement de ressources numériques externes ;
* le regroupement de plusieurs fichiers au sein d'une même ressource ;
* le versionnement indépendant des ressources ;
* la sélection des versions actives ;
* la vérification de l'intégrité des fichiers ;
* la création de relations de provenance entre versions ;
* l'identification des dépendances entre ressources ;
* l'identification des ressources potentiellement obsolètes ;
* la sauvegarde et le rechargement du projet dans un fichier AAS JSON.

Le programme est notamment destiné aux applications industrielles de gestion de jumeaux numériques, de simulation et de planification d'opérations de démantèlement nucléaire.

Le programme reste indépendant de SAFE Studio, de DTXS et du projet DORADO.

---

## 2. Principes de conservation du fichier AAS

### 2.1 Modèle maître

Le modèle AAS chargé reste la source de vérité du programme.

Les représentations simplifiées exposées par l'API ne doivent pas être utilisées pour reconstruire intégralement le fichier AAS lors de la sauvegarde.

Le programme modifie directement l'environnement AAS chargé en mémoire.

Les index internes des scènes, ressources, versions et relations constituent des vues simplifiées du modèle AAS.

La sauvegarde doit sérialiser directement l'environnement AAS actuellement chargé et modifié en mémoire.

### 2.2 Profil métier

Le programme définit un profil métier spécifique au métamodèle AAS.

Ce profil permet de représenter les concepts suivants :

* Project ;
* Scene ;
* Resource ;
* Version ;
* Relationship.

Ces concepts ne constituent pas de nouveaux types du métamodèle AAS.

Ils sont représentés exclusivement à travers les types natifs du standard.

Le programme doit produire des documents conformes au métamodèle AAS 3.1.2.

La conformité au métamodèle AAS ne suffit cependant pas à garantir la compatibilité avec `aas-cli`.

Un fichier AAS doit également respecter le profil métier défini dans cette spécification.

Les fichiers AAS ne respectant pas ce profil doivent être refusés avec une erreur explicite.

### 2.3 Conservation des données natives

Les sous-modèles supplémentaires et les éléments AAS natifs non gérés par l'API doivent être conservés.

Le programme ne doit pas supprimer ou modifier ces éléments, sauf lorsqu'ils appartiennent directement à une entité faisant l'objet d'une suppression autorisée.

Lorsqu'une modification risque d'invalider une référence native existante, la commande doit être refusée.

Les données utilisant un métamodèle non supporté doivent être refusées explicitement.

Le programme ne doit pas supprimer silencieusement les attributs ou éléments qu'il ne sait pas désérialiser.

### 2.4 Fichiers externes

Les ressources métier sont conservées dans des fichiers externes au fichier AAS.

Le contenu de ces fichiers est considéré comme opaque.

Le programme ne doit notamment pas :

* interpréter les entités d'un fichier IFC ;
* interpréter les voxels d'un fichier RAW ;
* interpréter le contenu d'un fichier MHD ;
* interpréter la géométrie d'un fichier GDML ;
* désérialiser les données métier d'un record JSON ;
* exécuter des simulations ;
* modifier les fichiers référencés.

Le programme peut lire les octets d'un fichier exclusivement pour déterminer sa taille et calculer son empreinte numérique.

### 2.5 Responsabilités externes

Les opérations suivantes relèvent exclusivement de l'application cliente :

* téléchargement des fichiers ;
* téléversement des fichiers ;
* synchronisation avec un serveur distant ;
* gestion du stockage cloud ;
* création des fichiers métier ;
* conservation physique des anciennes versions ;
* suppression physique des fichiers ;
* orchestration des simulations ;
* interprétation des données métier ;
* coordination des clients connectés ;
* gestion des accès concurrents.

Aucune dépendance directe à un service réseau ne doit être introduite dans `aas-cli`.

---

## 3. Modèle chargé en mémoire

### 3.1 Projet

Un projet représente un ensemble cohérent de scènes numériques.

Un projet peut notamment correspondre :

* à une installation industrielle ;
* à un site industriel ;
* à une centrale nucléaire ;
* à un projet de construction ;
* à un projet de démantèlement.

Par exemple, le démantèlement de la centrale nucléaire d'Ignalina peut constituer un projet contenant plusieurs scènes représentant des bâtiments, des pièces ou des zones de travail.

Un projet contient :

* des informations générales ;
* une collection de scènes ;
* une collection de relations de provenance.

### 3.2 Scènes

Une scène représente un environnement numérique autonome au sein d'un projet.

Une scène peut notamment correspondre :

* à un bâtiment ;
* à un étage ;
* à une pièce ;
* à une installation ;
* à une zone de simulation ;
* à une zone de travail.

Chaque scène contient un ensemble de ressources.

Une scène appartient exclusivement à un projet.

Les scènes ne constituent pas des fichiers AAS indépendants.

Toutes les scènes sont directement intégrées au modèle AAS du projet.

Il n'existe aucune hiérarchie de scènes dans la première version du programme.

### 3.3 Ressources

Une ressource représente un artefact numérique identifiable.

Une ressource peut notamment correspondre :

* à un modèle IFC ;
* à une géométrie GDML ;
* à un champ de radiation RAW et MHD ;
* à un record JSON ;
* à une configuration d'avatar ;
* à une trajectoire ;
* à un rapport ;
* à un résultat de simulation.

Une ressource appartient exclusivement à une scène.

Une ressource peut posséder plusieurs versions.

Chaque ressource possède au maximum une version active.

### 3.4 Versions

Une version représente un état identifiable d'une ressource.

Une version référence un ou plusieurs fichiers physiques.

Chaque version possède :

* un identifiant ;
* un numéro de version ;
* une date de création ;
* un auteur éventuel ;
* une description éventuelle ;
* une collection de fichiers ;
* un état de verrouillage de sa provenance.

Les fichiers associés à une version et leurs métadonnées sont immuables après la création de cette version.

Une nouvelle modification du contenu d'une ressource nécessite la création d'une nouvelle version.

### 3.5 Relations

Une relation représente une dépendance sémantique entre deux versions de ressources.

Les relations peuvent être établies :

* entre deux ressources d'une même scène ;
* entre des ressources appartenant à des scènes différentes ;
* entre plusieurs versions d'une même ressource.

Les relations permettent notamment d'exprimer :

* qu'une géométrie de simulation dérive d'un modèle IFC ;
* qu'un champ de radiation dérive d'une géométrie de simulation ;
* qu'une estimation dosimétrique utilise un champ de radiation ;
* qu'un résultat de mission utilise une configuration d'avatar ;
* qu'une version dérive d'une version précédente.

### 3.6 Structure logique

```text
Project
├── Scene A
│   ├── Resource A
│   │   ├── Version 1
│   │   │   └── Files
│   │   └── Version 2
│   │       └── Files
│   └── Resource B
│       └── Version 1
│           └── Files
├── Scene B
│   └── Resource C
│       └── Version 1
│           └── Files
└── Relationships
```

### 3.7 Session unique

Un seul projet peut être chargé à la fois.

Un projet est entièrement chargé en mémoire.

Le chargement d'un projet charge :

* les informations générales du projet ;
* toutes les scènes ;
* toutes les ressources ;
* toutes les versions ;
* toutes les références de fichiers ;
* toutes les relations.

Le chargement du projet ne charge pas le contenu des fichiers référencés.

Aucun autre fichier AAS n'est chargé automatiquement.

Une session commence après une commande `create` ou `load` réussie.

Une nouvelle session invalide les identifiants de session précédents.

---

## 4. Identifiants

### 4.1 Identifiants de session

Chaque objet métier indexé possède un identifiant opaque de session.

Exemples :

```text
scene:1
resource:2
version:3
relationship:4
```

Les identifiants de session doivent être uniques pendant toute la durée de vie du processus.

Un identifiant supprimé ou invalidé ne doit jamais être réattribué pendant cette durée.

Le client ne doit jamais générer lui-même un identifiant de session.

Il doit exclusivement réutiliser les identifiants retournés par l'API.

Les identifiants de session des objets non supprimés restent stables pendant la session courante.

### 4.2 Identifiants persistants

Chaque scène, ressource, version et relation possède également un identifiant global persistant.

Cet identifiant est exposé dans le champ :

```text
globalId
```

Les identifiants persistants sont générés par le programme lors de la création des objets.

Ils utilisent des UUID version 4 représentés sous forme d'URN.

Exemple :

```text
urn:uuid:550e8400-e29b-41d4-a716-446655440000
```

Les identifiants persistants :

* sont conservés dans le fichier AAS ;
* restent identiques après sauvegarde et rechargement ;
* ne dépendent pas du nom de l'objet ;
* ne dépendent pas du chemin des fichiers ;
* ne peuvent pas être modifiés par l'API ;
* ne doivent pas être réutilisés après suppression.

Les identifiants persistants des objets métier ne constituent pas des attributs natifs `Identifiable.id` pour les éléments AAS qui ne sont pas de type `Identifiable`.

Ils sont représentés à travers le profil métier défini dans la section 12.

### 4.3 Identifiants du projet

Le projet possède deux identifiants globaux distincts :

* `aasId` : identifiant global de l'Asset Administration Shell ;
* `globalAssetId` : identifiant global de l'actif numérique représenté.

Ces deux identifiants sont générés lors de la création du projet.

Ils restent immuables pendant toute la durée de vie du projet.

Le projet ne possède pas d'identifiant de session puisqu'un seul projet peut être chargé à la fois.

### 4.4 Identifiants de requêtes

Le champ `id` situé à la racine d'une requête JSONL représente exclusivement son identifiant de corrélation.

Il est indépendant des identifiants de session et des identifiants persistants.

---

## 5. Protocole JSONL

### 5.1 Requête

Chaque requête tient sur une seule ligne JSON.

La structure exacte d'une requête est :

```json
{
  "id":"request-42",
  "command":"sceneGet",
  "params":{
    "id":"scene:1"
  }
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | chaîne non vide | Identifiant de corrélation choisi par le client. |
| `command` | chaîne non vide | Nom exact de la commande. |
| `params` | objet JSON | Paramètres exacts de la commande. |

Les trois champs sont obligatoires.

Aucun autre champ de premier niveau n'est autorisé.

### 5.2 Réponse en succès

Chaque réponse en succès utilise exactement la structure suivante :

```json
{
  "id":"request-42",
  "ok":true,
  "result":{}
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | chaîne | Identifiant de la requête correspondante. |
| `ok` | booléen | Toujours `true`. |
| `result` | valeur JSON | Résultat spécifique à la commande. |

Aucun champ `error` ne doit être présent dans une réponse en succès.

### 5.3 Réponse en erreur

Chaque réponse en erreur utilise exactement la structure suivante :

```json
{
  "id":"request-42",
  "ok":false,
  "error":{
    "code":"ENTITY_NOT_FOUND",
    "message":"Scene scene:1 does not exist",
    "details":{}
  }
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | chaîne ou `null` | Identifiant de la requête correspondante. |
| `ok` | booléen | Toujours `false`. |
| `error.code` | chaîne | Code d'erreur normalisé. |
| `error.message` | chaîne | Description lisible de l'erreur. |
| `error.details` | objet JSON | Informations supplémentaires éventuelles. |

Aucun champ `result` ne doit être présent dans une réponse en erreur.

Les messages d'erreur retournés par le programme sont écrits en anglais.

### 5.4 Contraintes d'entrée et de sortie

Les règles suivantes sont obligatoires :

* `stdin` est exclusivement utilisé pour recevoir les requêtes JSONL ;
* `stdout` est exclusivement utilisé pour écrire les réponses JSONL ;
* `stderr` est utilisé pour les logs techniques ;
* chaque requête occupe exactement une ligne ;
* chaque réponse occupe exactement une ligne ;
* chaque réponse est immédiatement flushée ;
* l'encodage utilisé est UTF-8 ;
* aucune sortie parasite ne doit être écrite sur `stdout` ;
* aucune bannière de démarrage ne doit être écrite sur `stdout` ;
* chaque requête non vide retourne une réponse ;
* les commandes sont exécutées séquentiellement ;
* une erreur récupérable ne doit pas interrompre le processus.

Les lignes entièrement vides ou contenant uniquement des espaces peuvent être ignorées.

La fermeture de `stdin` entraîne la terminaison du processus sans sauvegarde implicite.

### 5.5 Caractère normatif et strict du protocole

Les structures des requêtes, des réponses et des paramètres définies dans cette spécification sont normatives.

L'implémentation doit respecter exactement :

* les noms de commandes ;
* la casse des noms de commandes ;
* les noms des champs ;
* les types JSON ;
* les structures JSON ;
* les valeurs d'énumération ;
* les paramètres obligatoires ;
* les paramètres facultatifs ;
* les valeurs par défaut explicitement documentées.

Aucun format alternatif ne doit être accepté.

Le programme ne doit notamment pas accepter :

* des commandes textuelles ;
* des paramètres positionnels ;
* un champ `args` à la place de `params` ;
* un champ `method` à la place de `command` ;
* des alias de commandes ;
* une casse différente ;
* des champs supplémentaires ;
* des conversions implicites de types.

Une commande sans paramètre utilise obligatoirement :

```json
{
  "id":"request-42",
  "command":"sceneGetAll",
  "params":{}
}
```

### 5.6 Validation stricte des champs

Les champs supplémentaires sont interdits à tous les niveaux des structures de paramètres.

Les valeurs JSON ne doivent jamais être automatiquement converties.

Exemples :

* `"42"` est invalide lorsqu'un entier est attendu ;
* `42` est invalide lorsqu'une chaîne est attendue ;
* `1` est invalide lorsqu'un booléen est attendu ;
* `"true"` est invalide lorsqu'un booléen est attendu ;
* `""` est invalide lorsqu'une chaîne non vide est attendue ;
* `null` est invalide sauf lorsque cette valeur est explicitement autorisée.

Les clés JSON dupliquées doivent être refusées.

L'absence d'un paramètre facultatif ne doit pas être confondue avec la présence d'une valeur `null`.

### 5.7 Requête JSON invalide

Lorsqu'une ligne ne contient pas un objet JSON valide, la réponse utilise :

```json
{
  "id":null,
  "ok":false,
  "error":{
    "code":"INVALID_JSON",
    "message":"Invalid JSONL request",
    "details":{}
  }
}
```

Lorsque la racine JSON est valide mais que le champ `id` est absent ou invalide, la réponse utilise également `"id":null`, avec le code `INVALID_PARAMETERS`.

### 5.8 Nombre de réponses

Toutes les commandes produisent exactement une ligne de réponse.

Le programme ne fournit aucun mécanisme de streaming.

Le programme ne produit aucune notification spontanée.

Les opérations potentiellement longues, notamment les calculs SHA-256, restent synchrones.

---

## 6. Projet

### 6.1 Définition

Un projet représente l'actif numérique principal du fichier AAS.

Chaque fichier AAS géré par le programme contient exactement une Asset Administration Shell principale.

Cette AAS représente le projet dans son ensemble.

### 6.2 Structure retournée

```json
{
  "aasId":"urn:uuid:550e8400-e29b-41d4-a716-446655440000",
  "globalAssetId":"urn:uuid:550e8400-e29b-41d4-a716-446655440001",
  "name":"Ignalina NPP Decommissioning",
  "description":"Decommissioning digital twin project",
  "createdAt":"2026-12-09T10:00:00Z",
  "updatedAt":"2026-12-09T10:00:00Z",
  "sceneIds":[
    "scene:1",
    "scene:2"
  ],
  "path":"/projects/ignalina/project.aas.json",
  "dirty":false
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `aasId` | GlobalId | Identifiant de l'AAS. |
| `globalAssetId` | GlobalId | Identifiant de l'actif numérique. |
| `name` | chaîne non vide | Nom du projet. |
| `description` | chaîne | Description du projet. |
| `createdAt` | DateTime | Date de création. |
| `updatedAt` | DateTime | Date de dernière modification effective. |
| `sceneIds` | tableau de SessionId | Scènes appartenant au projet. |
| `path` | chaîne non vide | Chemin absolu du manifeste courant ou prévu. |
| `dirty` | booléen | Présence de modifications non sauvegardées. |

### 6.3 Champs modifiables

Les champs modifiables sont exclusivement :

```text
name
description
```

Les identifiants et dates sont gérés par le programme.

### 6.4 Date de modification

La propriété `updatedAt` est mise à jour après chaque mutation effective du modèle.

Cela comprend notamment :

* la modification des informations du projet ;
* la création d'une scène ;
* la modification d'une ressource ;
* la création d'une version ;
* l'activation d'une version ;
* la création ou la modification d'une relation ;
* une suppression autorisée.

Les commandes de lecture et de vérification ne modifient pas `updatedAt`.

Une opération idempotente ne modifie pas `updatedAt`.

La sauvegarde seule ne modifie pas `updatedAt`.

---

## 7. Scènes

### 7.1 Définition

Une scène représente un ensemble de ressources numériques appartenant à une même unité fonctionnelle ou spatiale.

Le programme ne définit aucune interprétation géométrique de la scène.

La scène ne possède pas obligatoirement de modèle IFC.

Une scène peut être vide.

### 7.2 Structure retournée

```json
{
  "id":"scene:1",
  "globalId":"urn:uuid:550e8400-e29b-41d4-a716-446655440002",
  "name":"Building A",
  "description":"Main reactor building",
  "createdAt":"2026-12-09T10:00:00Z",
  "updatedAt":"2026-12-09T10:00:00Z",
  "resourceIds":[
    "resource:1",
    "resource:2"
  ]
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | SessionId | Identifiant de session. |
| `globalId` | GlobalId | Identifiant persistant. |
| `name` | chaîne non vide | Nom de la scène. |
| `description` | chaîne | Description de la scène. |
| `createdAt` | DateTime | Date de création. |
| `updatedAt` | DateTime | Date de dernière modification. |
| `resourceIds` | tableau de SessionId | Ressources appartenant à la scène. |

### 7.3 Champs modifiables

Les champs modifiables sont exclusivement :

```text
name
description
```

Les noms des scènes ne constituent pas des identifiants.

Plusieurs scènes peuvent posséder le même nom.

La modification du nom d'une scène ne doit entraîner aucune modification des références AAS ni des chemins de fichiers.

### 7.4 Date de modification

La date `updatedAt` d'une scène est mise à jour lorsqu'une mutation effective concerne :

* ses informations générales ;
* une de ses ressources ;
* une version de ses ressources ;
* la sélection d'une version active ;
* une relation dont la version source appartient à la scène.

---

## 8. Ressources

### 8.1 Définition

Une ressource représente un artefact numérique indépendant de son format de stockage.

Le programme ne doit pas créer de classes métier spécifiques à chaque format de fichier.

Toutes les ressources utilisent la même structure.

### 8.2 Types de ressources

Chaque ressource possède une propriété `type`.

Cette propriété est une chaîne non vide permettant de catégoriser la ressource.

Exemples :

```text
IFC
GDML
RADIATION_FIELD
RECORD
DOCUMENT
SIMULATION_REPORT
DOSE_ASSESSMENT
```

Ces valeurs ne constituent pas une énumération fermée.

Le client peut définir ses propres types de ressources.

Les types respectent l'expression régulière suivante :

```text
^[A-Z][A-Z0-9_]*$
```

Le programme ne doit pas déduire le type d'une ressource à partir de l'extension d'un fichier.

Le type d'une ressource est immuable après sa création.

### 8.3 Ressources multifichiers

Une ressource peut être représentée par plusieurs fichiers complémentaires.

Exemples :

| Ressource | Fichiers |
| --- | --- |
| IFC model | `building.ifc` |
| Radiation field | `field.raw`, `field.mhd` |
| Simulation geometry | `geometry.gdml` |
| Operator configuration | `operator.json` |
| Simulation report | `report.json`, `report.pdf` |

Les fichiers constituant une version sont gérés ensemble.

La modification d'un seul fichier nécessite la création d'une nouvelle version de la ressource.

Le programme ne vérifie pas la cohérence métier entre ces fichiers.

Il ne vérifie notamment pas qu'un fichier MHD référence correctement le fichier RAW associé.

### 8.4 Structure retournée

```json
{
  "id":"resource:1",
  "globalId":"urn:uuid:550e8400-e29b-41d4-a716-446655440003",
  "sceneId":"scene:1",
  "name":"Building Model",
  "description":"Main IFC model",
  "type":"IFC",
  "createdAt":"2026-12-09T10:00:00Z",
  "updatedAt":"2026-12-09T10:00:00Z",
  "activeVersionId":"version:2",
  "versionIds":[
    "version:1",
    "version:2"
  ]
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | SessionId | Identifiant de session. |
| `globalId` | GlobalId | Identifiant persistant. |
| `sceneId` | SessionId | Scène propriétaire. |
| `name` | chaîne non vide | Nom de la ressource. |
| `description` | chaîne | Description de la ressource. |
| `type` | ResourceType | Type de ressource. |
| `createdAt` | DateTime | Date de création. |
| `updatedAt` | DateTime | Date de dernière modification. |
| `activeVersionId` | SessionId ou `null` | Version active. |
| `versionIds` | tableau de SessionId | Versions disponibles. |

### 8.5 Champs modifiables

Les champs directement modifiables sont :

```text
name
description
```

Les propriétés suivantes ne peuvent pas être modifiées directement :

```text
id
globalId
sceneId
type
createdAt
updatedAt
activeVersionId
versionIds
```

Une ressource ne peut pas être déplacée vers une autre scène dans la première version du programme.

### 8.6 Version active

Lors de la création d'une ressource, sa version active est :

```json
null
```

La création d'une version ne l'active pas automatiquement.

La sélection de la version active est exclusivement effectuée à travers la commande :

```text
versionActivate
```

Plusieurs versions peuvent exister simultanément.

Une seule version peut être active.

L'activation d'une ancienne version ne supprime aucune version plus récente.

---

## 9. Versions

### 9.1 Définition

Une version représente un état immuable des fichiers et des métadonnées d'une ressource.

Une version doit référencer au moins un fichier.

Une version ne peut être créée que si tous ses fichiers sont disponibles localement et lisibles.

### 9.2 Numérotation

Chaque version possède un numéro entier positif.

La numérotation commence à `1` pour chaque ressource.

Une nouvelle version reçoit automatiquement le numéro suivant le plus grand numéro existant.

Exemple :

```text
1
2
3
4
```

Le client ne fournit pas le numéro de version.

Le numéro d'une version ne peut jamais être modifié.

Les numéros de versions d'une ressource ne doivent jamais être réutilisés.

### 9.3 Structure retournée

```json
{
  "id":"version:1",
  "globalId":"urn:uuid:550e8400-e29b-41d4-a716-446655440004",
  "resourceId":"resource:1",
  "number":1,
  "description":"Initial version",
  "createdAt":"2026-12-09T10:00:00Z",
  "createdBy":"Quentin",
  "active":false,
  "sealed":false,
  "files":[
    {
      "path":"scenes/building-a/ifc/building-v1.ifc",
      "contentType":"application/octet-stream",
      "role":"MODEL",
      "size":123456,
      "sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  ]
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | SessionId | Identifiant de session. |
| `globalId` | GlobalId | Identifiant persistant. |
| `resourceId` | SessionId | Ressource propriétaire. |
| `number` | entier positif | Numéro de version. |
| `description` | chaîne | Description de la version. |
| `createdAt` | DateTime | Date de création. |
| `createdBy` | chaîne ou `null` | Auteur déclaré. |
| `active` | booléen | Indique si la version est active. |
| `sealed` | booléen | Indique si la provenance est définitivement figée. |
| `files` | tableau de FileInfo | Fichiers référencés. |

### 9.4 Immutabilité

Les propriétés suivantes sont immuables après création :

```text
globalId
resourceId
number
description
createdAt
createdBy
files
```

Il n'existe aucune commande :

```text
versionUpdate
versionDelete
```

Une erreur dans les fichiers ou leurs métadonnées doit être corrigée par la création d'une nouvelle version.

Les propriétés `active` et `sealed` décrivent le cycle de vie de la version.

Elles ne constituent pas des modifications de son contenu.

### 9.5 Verrouillage de la provenance

Lors de la création d'une version :

```json
{
  "active":false,
  "sealed":false
}
```

Les relations de provenance sortantes peuvent être ajoutées, modifiées ou supprimées tant que la version source n'est pas verrouillée.

Lors de la première activation d'une version :

```json
{
  "active":true,
  "sealed":true
}
```

Le verrouillage est définitif.

Lorsqu'une version précédemment active est remplacée par une autre version :

```json
{
  "active":false,
  "sealed":true
}
```

La provenance d'une version verrouillée ne peut plus être modifiée.

Une version ne peut être utilisée comme dépendance d'une autre version que si elle est verrouillée.

Ainsi, toute dépendance enregistrée pointe vers un état dont le contenu et la provenance sont figés.

### 9.6 Activation

L'activation sélectionne la version active d'une ressource.

Avant activation, le programme vérifie :

* que la version existe ;
* que ses fichiers sont disponibles ;
* que leurs tailles correspondent aux tailles enregistrées ;
* que leurs empreintes SHA-256 correspondent aux empreintes enregistrées ;
* que ses relations de provenance sont structurellement valides ;
* que les versions dont elle dépend sont verrouillées.

Le programme ne vérifie pas automatiquement l'intégrité physique de tous les fichiers des dépendances transitives.

L'activation d'une version potentiellement obsolète est autorisée.

Cela permet notamment de consulter une ancienne configuration scientifique.

Le client peut utiliser les commandes de provenance pour déterminer les incohérences potentielles avec les autres versions actives.

### 9.7 Auteur

Le champ `createdBy` est fourni facultativement par le client.

Il représente un auteur déclaré.

Le programme ne vérifie pas l'identité de cet auteur.

Ce champ ne constitue ni une signature électronique ni une preuve d'authenticité.

---

## 10. Fichiers

### 10.1 Définition

Un fichier représente une ressource physique externe référencée par une version.

Un fichier contient uniquement des métadonnées.

### 10.2 Structure d'entrée

```json
{
  "path":"scenes/building-a/radiation/field-v1.raw",
  "contentType":"application/octet-stream",
  "role":"VOLUME"
}
```

| Champ | Type | Obligatoire | Description |
| --- | --- | --- | --- |
| `path` | RelativePath | Oui | Chemin relatif au répertoire du manifeste. |
| `contentType` | chaîne non vide | Oui | Type MIME déclaré. |
| `role` | chaîne non vide ou `null` | Non | Rôle du fichier dans la ressource. |

La valeur par défaut de `role` est `null`.

Le programme ne déduit pas automatiquement le type MIME.

Il ne vérifie pas que le contenu du fichier correspond au type MIME déclaré.

### 10.3 Structure retournée

```json
{
  "path":"scenes/building-a/radiation/field-v1.raw",
  "contentType":"application/octet-stream",
  "role":"VOLUME",
  "size":1048576,
  "sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `path` | RelativePath | Chemin relatif du fichier. |
| `contentType` | chaîne non vide | Type MIME déclaré. |
| `role` | chaîne non vide ou `null` | Rôle du fichier. |
| `size` | entier non négatif | Taille du fichier en octets. |
| `sha256` | SHA256 | Empreinte du contenu. |

Les champs `size` et `sha256` sont exclusivement calculés par le programme.

Ils ne sont pas acceptés dans les structures d'entrée de création.

### 10.4 Chemins relatifs

Tous les fichiers métier sont référencés relativement au répertoire contenant le manifeste AAS.

Exemple :

```text
project/
├── project.aas.json
└── scenes/
    ├── building-a/
    │   ├── ifc/
    │   │   ├── building-v1.ifc
    │   │   └── building-v2.ifc
    │   ├── simulation/
    │   │   └── geometry-v1.gdml
    │   ├── radiation/
    │   │   ├── field-v1.raw
    │   │   └── field-v1.mhd
    │   └── records/
    │       └── mission-v1.json
    └── building-b/
        └── ifc/
            └── building-v1.ifc
```

Pour un manifeste situé à :

```text
/projects/ignalina/project.aas.json
```

le chemin relatif :

```text
scenes/building-a/ifc/building-v1.ifc
```

est résolu vers :

```text
/projects/ignalina/scenes/building-a/ifc/building-v1.ifc
```

Le répertoire courant du processus ne doit jamais être utilisé comme base de résolution des ressources.

### 10.5 Contraintes des chemins

Les chemins de ressources doivent :

* être relatifs ;
* utiliser `/` comme séparateur ;
* référencer un fichier ;
* être exprimés en UTF-8 ;
* ne contenir aucun segment vide ;
* ne contenir aucun segment `.` ou `..` ;
* ne contenir aucun caractère de contrôle ;
* être valides sur Windows, macOS et Linux.

Les chemins absolus, lecteurs Windows, chemins UNC et URI distantes sont interdits.

Les chemins utilisant des liens symboliques ou des points de jonction sont interdits pour les ressources gérées.

Le programme doit vérifier que le fichier résolu reste à l'intérieur du répertoire du projet.

Le fichier AAS lui-même ne peut pas être référencé comme fichier d'une ressource.

Les chemins sont retournés par l'API sous leur forme relative.

Lors de la sérialisation AAS, ils sont représentés sous forme de références URI relatives, avec encodage des caractères nécessaires.

Cette résolution relative au répertoire du manifeste constitue une convention du profil `aas-cli`.

### 10.6 Calcul SHA-256

Le programme utilise SHA-256 pour vérifier l'intégrité des fichiers.

L'empreinte est représentée par une chaîne hexadécimale de 64 caractères minuscules.

Exemple :

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Les fichiers doivent être lus par blocs.

Le programme ne doit pas charger intégralement un fichier volumineux en mémoire pour calculer son empreinte.

La taille enregistrée doit correspondre au nombre d'octets effectivement lus.

Si le programme détecte une modification du fichier pendant sa lecture, l'opération doit échouer.

### 10.7 Conservation physique des versions

Les fichiers référencés par une version doivent rester disponibles dans leur état initial.

Le programme ne crée aucune copie de sauvegarde des fichiers métier.

Le programme ne déplace aucun fichier métier.

La conservation physique des anciennes versions relève de l'application cliente.

Deux versions peuvent référencer un même chemin uniquement si elles attendent exactement la même taille et la même empreinte SHA-256.

Lorsqu'un contenu évolue, le nouveau contenu doit être enregistré dans un fichier distinct.

Exemple valide :

```text
building-v1.ifc
building-v2.ifc
```

Exemple invalide :

```text
Version 1 -> building.ifc (hash A)
Version 2 -> building.ifc (hash B)
```

Cette dernière situation doit être refusée avec :

```text
FILE_VERSION_CONFLICT
```

Le programme doit également détecter les conflits entre chemins désignant le même fichier physique lorsque cette identité est accessible sur le système de fichiers.

Une empreinte SHA-256 ne garantit pas à elle seule l'immutabilité physique ou l'authenticité d'un fichier.

### 10.8 Vérification des fichiers

La vérification d'un fichier peut produire les états suivants :

| État | Description |
| --- | --- |
| `VALID` | Taille et empreinte conformes. |
| `MISSING` | Fichier absent. |
| `SIZE_MISMATCH` | Taille différente de la taille enregistrée. |
| `HASH_MISMATCH` | Empreinte différente de l'empreinte enregistrée. |
| `UNREADABLE` | Fichier inaccessible ou impossible à lire. |
| `INVALID_PATH` | Chemin ne respectant pas les règles de résolution. |
| `CHANGED_DURING_READ` | Modification détectée pendant la lecture. |

La vérification de la taille est effectuée avant le calcul de l'empreinte.

Si la taille est différente, aucun calcul SHA-256 supplémentaire n'est nécessaire.

La vérification ne modifie jamais les valeurs enregistrées.

---

## 11. Relations et provenance

### 11.1 Définition

Une relation exprime une dépendance entre deux versions.

Une relation possède :

* une version source ;
* une version cible ;
* un identifiant sémantique ;
* un identifiant persistant.

La direction est toujours :

```text
Dependent version -> Dependency version
```

Exemple :

```text
Radiation Field V1
    -> Simulation Geometry V2
    -> IFC Model V3
```

La version source dépend de la version cible.

La direction ne doit jamais être inversée implicitement.

### 11.2 Sémantique des relations

Chaque relation possède une propriété `type`.

Cette propriété contient un identifiant sémantique exprimé sous forme d'URI absolue.

Exemples :

```text
http://www.w3.org/ns/prov#wasDerivedFrom
http://www.w3.org/ns/prov#wasRevisionOf
urn:aas-cli:relation:dependsOn
urn:aas-cli:relation:usesRadiationField
urn:aas-cli:relation:usesAvatarConfiguration
```

L'utilisation des concepts PROV-O est encouragée lorsque leur sémantique correspond effectivement à la relation exprimée.

Le programme ne fournit pas de moteur d'inférence ontologique.

Tous les types de relations sont interprétés par le programme comme des dépendances dirigées.

Le programme ne doit pas utiliser des relations symétriques ou des concepts dont la direction sémantique est incompatible avec cette convention.

### 11.3 Structure retournée

```json
{
  "id":"relationship:1",
  "globalId":"urn:uuid:550e8400-e29b-41d4-a716-446655440005",
  "sourceId":"version:3",
  "targetId":"version:1",
  "type":"http://www.w3.org/ns/prov#wasDerivedFrom",
  "editable":true
}
```

| Champ | Type | Description |
| --- | --- | --- |
| `id` | SessionId | Identifiant de session. |
| `globalId` | GlobalId | Identifiant persistant. |
| `sourceId` | SessionId | Version dépendante. |
| `targetId` | SessionId | Version utilisée. |
| `type` | URI absolue | Signification sémantique de la relation. |
| `editable` | booléen | Indique si la relation peut être modifiée. |

La propriété `editable` est calculée à partir de l'état de verrouillage de la version source.

### 11.4 Relations autorisées

Une relation doit respecter les contraintes suivantes :

* la source existe ;
* la cible existe ;
* les deux extrémités sont des versions ;
* les deux versions appartiennent au projet chargé ;
* la source et la cible sont différentes ;
* la version cible est verrouillée ;
* la version source n'est pas verrouillée lors d'une mutation ;
* la relation ne crée aucun cycle.

Les relations inter-scènes sont autorisées.

### 11.5 Unicité

Le triplet suivant doit être unique :

```text
sourceId
targetId
type
```

Plusieurs relations de types différents peuvent exister entre deux mêmes versions.

La création d'une relation identique à une relation existante doit être refusée.

### 11.6 Graphe de provenance

L'ensemble des versions et des relations constitue un graphe orienté acyclique.

Les sommets sont les versions.

Les arêtes sont les relations.

Le programme doit permettre de parcourir ce graphe dans les deux directions.

### 11.7 Antécédents

Les antécédents d'une version représentent l'ensemble des versions dont elle dépend directement ou indirectement.

Exemple :

```text
Dose Assessment V1
    -> Radiation Field V2
        -> Simulation Geometry V1
            -> IFC Model V3
```

Les antécédents de `Dose Assessment V1` sont :

```text
Radiation Field V2
Simulation Geometry V1
IFC Model V3
```

La version initialement interrogée n'est jamais incluse dans ses propres antécédents.

### 11.8 Descendants

Les descendants d'une version représentent l'ensemble des versions qui dépendent directement ou indirectement de cette version.

Dans l'exemple précédent, les descendants de `IFC Model V3` sont :

```text
Simulation Geometry V1
Radiation Field V2
Dose Assessment V1
```

### 11.9 Obsolescence potentielle

Une version est potentiellement obsolète lorsqu'au moins une de ses dépendances directes ou indirectes n'est plus la version active de sa ressource.

Exemple initial :

```text
IFC Model V1 [ACTIVE]
Radiation Field V1 [ACTIVE]
Dose Assessment V1 [ACTIVE]

Radiation Field V1 -> IFC Model V1
Dose Assessment V1 -> Radiation Field V1
```

Après activation de `IFC Model V2` :

```text
IFC Model V1 [INACTIVE]
IFC Model V2 [ACTIVE]
Radiation Field V1 [ACTIVE, OUTDATED]
Dose Assessment V1 [ACTIVE, OUTDATED]
```

L'obsolescence est propagée transitivement.

Une dépendance dont la ressource ne possède aucune version active est également considérée comme incompatible avec l'état courant.

Le programme ne doit pas désactiver automatiquement les versions obsolètes.

Le programme ne doit pas supprimer les anciennes versions.

Le programme ne doit pas déclencher automatiquement une simulation.

L'obsolescence indique uniquement une différence entre le contexte historique de production et les versions actuellement sélectionnées.

Elle ne constitue pas une preuve d'invalidité scientifique.

### 11.10 Activités externes

La première version du programme ne gère pas d'entités `Activity` ou `Agent` indépendantes.

Une activité de simulation peut être documentée dans un record JSON référencé comme une ressource.

Ses relations de provenance peuvent être associées aux versions concernées.

Le programme ne doit pas interpréter le contenu du record.

---

## 12. Représentation AAS native

### 12.1 Environnement

Le fichier AAS utilise la sérialisation JSON standard de l'`Environment` AAS.

L'environnement contient :

```text
assetAdministrationShells
submodels
conceptDescriptions
```

Il contient exactement une `AssetAdministrationShell`.

Cette AAS représente le projet.

Les scènes ne sont pas représentées par des Asset Administration Shells indépendantes.

### 12.2 Asset Administration Shell

L'Asset Administration Shell utilise :

```text
id = Project.aasId
idShort = Project
```

L'`AssetInformation` associée utilise :

```text
assetKind = Instance
globalAssetId = Project.globalAssetId
```

L'AAS référence les trois sous-modèles principaux :

```text
ProjectInformation
Scenes
Provenance
```

Ces références utilisent des `ModelReference` natifs.

Chaque sous-modèle possède un identifiant global distinct et persistant.

### 12.3 Identifiants sémantiques du profil

Le namespace sémantique du profil version 1 est :

```text
urn:aas-cli:profile:1:
```

Les identifiants sémantiques des éléments principaux sont :

| Élément | Identifiant sémantique |
| --- | --- |
| ProjectInformation | `urn:aas-cli:profile:1:ProjectInformation` |
| Scenes | `urn:aas-cli:profile:1:Scenes` |
| Scene | `urn:aas-cli:profile:1:Scene` |
| Resource | `urn:aas-cli:profile:1:Resource` |
| Version | `urn:aas-cli:profile:1:Version` |
| FileEntry | `urn:aas-cli:profile:1:FileEntry` |
| Provenance | `urn:aas-cli:profile:1:Provenance` |

Ces identifiants sont propres au profil `aas-cli`.

Ils ne constituent pas des identifiants officiellement définis par l'IDTA.

Les identifiants sémantiques sont représentés à travers des `ExternalReference` contenant une clé `GlobalReference`.

### 12.4 Structure générale

```text
Environment
├── AssetAdministrationShell: Project
│   ├── AssetInformation
│   └── SubmodelReferences
│       ├── ProjectInformation
│       ├── Scenes
│       └── Provenance
│
├── Submodel: ProjectInformation
│   ├── ProfileVersion
│   ├── Name
│   ├── Description
│   ├── CreatedAt
│   └── UpdatedAt
│
├── Submodel: Scenes
│   ├── Scene_A
│   │   ├── GlobalId
│   │   ├── Name
│   │   ├── Description
│   │   ├── CreatedAt
│   │   ├── UpdatedAt
│   │   └── Resources
│   │       ├── Resource_A
│   │       │   ├── GlobalId
│   │       │   ├── Name
│   │       │   ├── Description
│   │       │   ├── Type
│   │       │   ├── CreatedAt
│   │       │   ├── UpdatedAt
│   │       │   ├── ActiveVersion
│   │       │   └── Versions
│   │       │       ├── Version_A
│   │       │       │   ├── GlobalId
│   │       │       │   ├── Number
│   │       │       │   ├── Description
│   │       │       │   ├── CreatedAt
│   │       │       │   ├── CreatedBy
│   │       │       │   ├── Sealed
│   │       │       │   └── Files
│   │       │       │       └── File_1
│   │       │       │           ├── Content
│   │       │       │           ├── Role
│   │       │       │           ├── Size
│   │       │       │           └── SHA256
│   │       │       └── Version_B
│   │       └── Resource_B
│   └── Scene_B
│
└── Submodel: Provenance
    └── Relationships
        ├── Relationship_A
        └── Relationship_B
```

Les noms suffixés par `A` et `B` sont utilisés uniquement pour illustrer la structure.

Les véritables `idShort` sont définis dans la section 12.11.

### 12.5 Sous-modèle ProjectInformation

Le sous-modèle contient les éléments suivants :

| idShort | Type AAS | valueType |
| --- | --- | --- |
| ProfileVersion | Property | xs:string |
| Name | Property | xs:string |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |

La valeur initiale de `ProfileVersion` est :

```text
1.0.0
```

Tous ces éléments sont obligatoires.

Une version de profil différente de celle supportée doit être refusée explicitement.

### 12.6 Sous-modèle Scenes

Chaque scène est représentée par une `SubmodelElementCollection`.

Les scènes sont directement contenues dans le sous-modèle `Scenes`.

Chaque collection de scène contient :

| idShort | Type AAS | valueType |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Name | Property | xs:string |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |
| Resources | SubmodelElementCollection | - |

Tous ces éléments sont obligatoires.

La collection `Resources` peut être vide.

### 12.7 Représentation des ressources

Chaque ressource est représentée par une `SubmodelElementCollection`.

Elle est contenue dans la collection `Resources` de sa scène propriétaire.

| idShort | Type AAS | valueType |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Name | Property | xs:string |
| Description | Property | xs:string |
| Type | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |
| ActiveVersion | ReferenceElement | - |
| Versions | SubmodelElementCollection | - |

Tous ces éléments sont obligatoires.

Lorsque la ressource ne possède aucune version active, le champ `value` du `ReferenceElement` ActiveVersion est absent.

La collection `Versions` peut être vide.

La version active est représentée par une `ModelReference` vers la collection représentant la version.

### 12.8 Représentation des versions

Chaque version est représentée par une `SubmodelElementCollection`.

Elle est contenue dans la collection `Versions` de sa ressource propriétaire.

| idShort | Type AAS | valueType |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Number | Property | xs:positiveInteger |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| CreatedBy | Property | xs:string |
| Sealed | Property | xs:boolean |
| Files | SubmodelElementCollection | - |

Tous ces éléments sont obligatoires à l'exception de `CreatedBy`.

Lorsque l'auteur est absent, l'élément `CreatedBy` est absent.

La propriété `active` n'est pas persistée dans chaque version.

Elle est déterminée à partir de la référence `ActiveVersion` de la ressource propriétaire.

### 12.9 Représentation des fichiers

Chaque entrée de fichier est représentée par une `SubmodelElementCollection`.

| idShort | Type AAS | valueType |
| --- | --- | --- |
| Content | File | - |
| Role | Property | xs:string |
| Size | Property | xs:unsignedLong |
| SHA256 | Property | xs:string |

L'élément `Content` utilise :

* `value` : URI relative du fichier ;
* `contentType` : type MIME déclaré.

L'élément `Role` est absent lorsque le rôle du fichier n'est pas renseigné.

Les autres éléments sont obligatoires.

La collection `Files` contient au moins une entrée.

Les entrées utilisent les `idShort` suivants :

```text
File_1
File_2
File_3
```

La numérotation commence à `1` et correspond à l'ordre des fichiers fourni lors de la création de la version.

### 12.10 Sous-modèle Provenance

Le sous-modèle contient une `SubmodelElementCollection` :

```text
Relationships
```

Cette collection contient les relations de provenance.

Chaque relation est représentée par un `RelationshipElement` natif.

Les attributs utilisés sont :

| Attribut AAS | Description |
| --- | --- |
| idShort | Identifiant local stable de la relation. |
| first | ModelReference vers la version source. |
| second | ModelReference vers la version cible. |
| semanticId | ExternalReference vers le type sémantique de la relation. |

L'identifiant persistant de la relation est encodé dans son `idShort`.

Aucune chaîne contenant un identifiant de session ne doit être utilisée comme référence persistante.

### 12.11 Génération des idShort

Les `idShort` des scènes, ressources, versions et relations sont dérivés de leurs UUID persistants.

Exemple :

```text
GlobalId:
urn:uuid:550e8400-e29b-41d4-a716-446655440000
```

Représentations possibles selon le type :

```text
Scene_550e8400e29b41d4a716446655440000
Resource_550e8400e29b41d4a716446655440000
Version_550e8400e29b41d4a716446655440000
Relationship_550e8400e29b41d4a716446655440000
```

Les tirets de l'UUID sont supprimés.

Les caractères hexadécimaux sont conservés en minuscules.

Le préfixe dépend exclusivement du type d'objet.

Les `idShort` ne dépendent jamais du nom affiché de l'objet.

Ils ne doivent jamais être modifiés après création.

Pour les scènes, ressources et versions, la propriété `GlobalId` doit correspondre à l'UUID encodé dans `idShort`.

Pour les relations, le `globalId` exposé par l'API est reconstruit à partir de l'UUID contenu dans `idShort`.

### 12.12 Références natives

Toutes les références entre éléments du projet utilisent des `ModelReference` natives.

Une référence vers une version contient les clés nécessaires pour identifier :

* le sous-modèle Scenes ;
* la collection Scene ;
* la collection Resources ;
* la collection Resource ;
* la collection Versions ;
* la collection Version.

La référence doit permettre d'identifier exactement une version.

Les références sont indépendantes des identifiants de session.

Aucune recherche de fichier AAS externe n'est nécessaire.

### 12.13 Sérialisation des propriétés

Les valeurs des propriétés AAS utilisent les représentations lexicales définies par leurs types XML Schema.

Par exemple :

```json
{
  "modelType":"Property",
  "idShort":"Number",
  "valueType":"xs:positiveInteger",
  "value":"1"
}
```

Une valeur numérique représentée sous forme de chaîne dans la sérialisation AAS est retournée sous forme de nombre JSON dans l'API métier.

Cette conversion interne ne constitue pas une conversion implicite des paramètres JSONL.

### 12.14 Données supplémentaires

Le programme doit conserver les données AAS supplémentaires compatibles avec le profil.

Il ne doit pas indexer comme objets métier des éléments ne possédant pas la structure et les identifiants sémantiques attendus.

Un élément utilisant un identifiant sémantique réservé au profil doit respecter les contraintes correspondantes.

Les collisions avec les `idShort` réservés doivent être refusées.

---

## 13. Types JSON communs

### 13.1 SessionId

Chaîne opaque non vide identifiant un objet de la session.

Exemple :

```text
scene:1
```

Le client ne doit pas interpréter sa structure.

### 13.2 GlobalId

Identifiant UUID version 4 représenté sous forme d'URN.

Exemple :

```text
urn:uuid:550e8400-e29b-41d4-a716-446655440000
```

### 13.3 DateTime

Date et heure UTC au format RFC 3339.

Exemple :

```text
2026-12-09T10:00:00Z
```

Les dates produites par le programme sont exprimées en UTC avec une précision à la seconde.

### 13.4 RelativePath

Chemin relatif conforme aux contraintes de la section 10.

### 13.5 ResourceType

Chaîne non vide respectant :

```text
^[A-Z][A-Z0-9_]*$
```

### 13.6 SHA256

Chaîne respectant :

```text
^[a-f0-9]{64}$
```

### 13.7 FileInput

```json
{
  "path":"resources/model.ifc",
  "contentType":"application/octet-stream",
  "role":"MODEL"
}
```

Les champs sont définis dans la section 10.2.

### 13.8 FileInfo

```json
{
  "path":"resources/model.ifc",
  "contentType":"application/octet-stream",
  "role":"MODEL",
  "size":123456,
  "sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
```

Les champs sont définis dans la section 10.3.

### 13.9 FileVerification

```json
{
  "path":"resources/model.ifc",
  "status":"VALID",
  "expectedSize":123456,
  "actualSize":123456,
  "expectedSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "actualSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
```

| Champ | Type |
| --- | --- |
| path | RelativePath |
| status | FileVerificationStatus |
| expectedSize | entier non négatif |
| actualSize | entier non négatif ou null |
| expectedSha256 | SHA256 |
| actualSha256 | SHA256 ou null |

Une valeur non disponible est retournée sous forme de `null`.

### 13.10 VersionVerification

```json
{
  "versionId":"version:1",
  "valid":true,
  "files":[]
}
```

| Champ | Type |
| --- | --- |
| versionId | SessionId |
| valid | booléen |
| files | tableau de FileVerification |

La valeur `valid` est vraie uniquement lorsque tous les fichiers possèdent l'état `VALID`.

### 13.11 ResourceVerification

```json
{
  "resourceId":"resource:1",
  "valid":true,
  "versions":[]
}
```

| Champ | Type |
| --- | --- |
| resourceId | SessionId |
| valid | booléen |
| versions | tableau de VersionVerification |

Une ressource ne possédant aucune version retourne un tableau vide et `valid:true`.

Cela signifie qu'aucune erreur d'intégrité n'a été détectée, et non que la ressource possède des données exploitables.

### 13.12 ValidationIssue

```json
{
  "code":"INVALID_REFERENCE",
  "message":"Active version reference cannot be resolved",
  "path":"Scenes.Scene_A.Resources.Resource_A.ActiveVersion"
}
```

| Champ | Type |
| --- | --- |
| code | chaîne non vide |
| message | chaîne non vide |
| path | chaîne non vide ou null |

Le chemin représente la localisation de l'erreur dans le modèle AAS lorsque celle-ci est disponible.

### 13.13 ProvenanceTraversal

```json
{
  "rootId":"version:1",
  "versionIds":[
    "version:2",
    "version:3"
  ],
  "relationshipIds":[
    "relationship:1",
    "relationship:2"
  ]
}
```

| Champ | Type |
| --- | --- |
| rootId | SessionId |
| versionIds | tableau de SessionId |
| relationshipIds | tableau de SessionId |

Chaque version et chaque relation apparaissent au maximum une fois dans les tableaux.

### 13.14 OutdatedVersion

```json
{
  "versionId":"version:3",
  "resourceId":"resource:2",
  "sceneId":"scene:1",
  "reasons":[
    {
      "dependencyResourceId":"resource:1",
      "requiredVersionId":"version:1",
      "activeVersionId":"version:2"
    }
  ]
}
```

Chaque raison identifie une version historique utilisée par la version analysée, différente de la version actuellement active.

Le champ `activeVersionId` peut être `null`.

Une raison identique ne doit apparaître qu'une seule fois.

### 13.15 Mise à jour partielle

Les commandes `Update` utilisent une mise à jour partielle.

Les champs absents restent inchangés.

Au moins un champ modifiable doit être fourni.

Une mise à jour dont toutes les valeurs sont identiques aux valeurs existantes est autorisée.

Elle ne modifie pas le modèle ni ses dates de modification.

### 13.16 Ordre des résultats

Les collections d'objets sont retournées dans l'ordre de leurs identifiants persistants, sauf disposition contraire.

Les versions d'une ressource sont retournées dans l'ordre croissant de leurs numéros.

Les fichiers d'une version sont retournés dans leur ordre d'enregistrement.

Les parcours de provenance utilisent un parcours en largeur.

Les relations rencontrées à une même étape sont parcourues dans l'ordre de leurs identifiants persistants.

L'ordre des résultats doit être déterministe.

---

## 14. Commandes disponibles

Le programme expose exactement 33 commandes.

Toutes les commandes retournent leur résultat à travers l'enveloppe JSONL définie dans la section 5.

Les structures décrites comme résultats correspondent exclusivement au contenu du champ `result`.

### 14.1 Commandes générales

#### ROUTE API : `help`

Retourne la liste des commandes disponibles.

Paramètres :

```json
{}
```

Résultat :

```json
{
  "commands":[
    {
      "command":"help",
      "description":"Returns available commands",
      "requiredParams":[],
      "optionalParams":[]
    },
    {
      "command":"load",
      "description":"Loads an AAS project",
      "requiredParams":["path"],
      "optionalParams":["discardChanges"]
    }
  ]
}
```

Le tableau `commands` contient exactement une entrée par commande implémentée.

Les entrées sont retournées dans l'ordre lexicographique des noms de commandes.

Cette commande ne nécessite aucun projet chargé.

---

#### ROUTE API : `getCapabilities`

Retourne les capacités de l'exécutable.

Paramètres :

```json
{}
```

Résultat :

```json
{
  "name":"aas-cli",
  "version":"0.1.0",
  "protocolVersion":"1.0.0",
  "profileVersion":"1.0.0",
  "aasMetamodelVersion":"3.1.2",
  "formats":["JSON"],
  "persistent":true,
  "singleSession":true,
  "resourceVersioning":true,
  "provenance":true,
  "fileIntegrityAlgorithms":["SHA-256"]
}
```

Le champ `version` correspond à la version réelle de l'exécutable.

Le champ `aasMetamodelVersion` doit correspondre à la version effectivement supportée et validée.

Le programme ne doit pas annoncer des fonctionnalités non implémentées.

Cette commande ne nécessite aucun projet chargé.

---

#### ROUTE API : `create`

Initialise un nouveau projet vide.

Paramètres :

```json
{
  "path":"./project.aas.json",
  "name":"Ignalina NPP Decommissioning",
  "description":"Decommissioning digital twin project"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| path | chaîne non vide | Oui | - |
| name | chaîne non vide | Oui | - |
| description | chaîne | Non | "" |
| discardChanges | booléen | Non | false |

Comportement :

* vérifie que le répertoire parent du chemin existe ;
* refuse un chemin de destination désignant déjà un fichier ;
* vérifie l'état de la session précédente ;
* crée une nouvelle AAS ;
* génère les identifiants du projet ;
* crée les trois sous-modèles obligatoires ;
* initialise les dates du projet ;
* initialise une collection de scènes vide ;
* initialise une collection de relations vide ;
* définit le chemin prévu du manifeste ;
* définit `dirty` à `true`.

Aucun fichier physique n'est créé par cette commande.

Si une session non sauvegardée est déjà chargée, la commande échoue avec `UNSAVED_CHANGES`, sauf si `discardChanges` vaut `true`.

La session précédente n'est remplacée qu'après la création complète et réussie du nouvel environnement.

Résultat :

```text
Project
```

---

#### ROUTE API : `load`

Charge un projet AAS existant.

Paramètres :

```json
{
  "path":"./project.aas.json"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| path | chaîne non vide | Oui | - |
| discardChanges | booléen | Non | false |

Comportement :

* vérifie l'état de la session précédente ;
* vérifie l'existence du fichier ;
* lit le document JSON ;
* désérialise l'environnement AAS ;
* vérifie sa conformité au métamodèle ;
* vérifie sa conformité au profil métier ;
* construit les index ;
* résout les références internes ;
* vérifie le graphe de provenance ;
* initialise les identifiants de session ;
* définit `dirty` à `false`.

Le chargement ne vérifie pas l'existence ni l'intégrité physique de tous les fichiers référencés.

Un projet dont certains fichiers sont absents localement peut être chargé.

Si le chargement échoue, la session précédemment chargée reste inchangée.

Si une session non sauvegardée existe, `discardChanges:true` est nécessaire pour autoriser son remplacement.

Résultat :

```text
Project
```

---

#### ROUTE API : `save`

Sauvegarde le projet courant.

Paramètres :

```json
{
  "path":"./project.aas.json"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| path | chaîne non vide | Oui | - |
| overwrite | booléen | Non | false |

Comportement :

* vérifie qu'un projet est chargé ;
* vérifie la destination ;
* valide le modèle AAS ;
* valide le profil métier ;
* sérialise directement l'environnement AAS ;
* écrit le contenu dans un fichier temporaire ;
* remplace atomiquement le fichier de destination ;
* met à jour le chemin du manifeste ;
* définit `dirty` à `false`.

Le chemin de destination doit appartenir au même répertoire que le manifeste courant ou prévu.

Cela évite de modifier implicitement la base de résolution des chemins relatifs.

La sauvegarde vers le chemin courant est autorisée sans `overwrite:true`, sauf lorsque ce chemin a été défini par `create` et qu'un fichier externe y est apparu depuis.

La sauvegarde vers un autre fichier existant nécessite `overwrite:true`.

Le programme ne crée aucun répertoire automatiquement.

La sauvegarde ne modifie aucun fichier métier.

Si la sauvegarde échoue, le modèle en mémoire reste chargé et son état `dirty` reste inchangé.

Résultat :

```text
Project
```

---

#### ROUTE API : `validate`

Vérifie la conformité du projet courant.

Paramètres :

```json
{}
```

La validation comprend :

* conformité au métamodèle AAS ;
* conformité au profil métier ;
* unicité des identifiants ;
* présence des propriétés obligatoires ;
* validité des références internes gérées ;
* cohérence des versions actives ;
* validité des chemins persistés ;
* cohérence des empreintes enregistrées ;
* absence de conflits de versions de fichiers ;
* cohérence des relations ;
* absence de cycles de provenance.

Cette commande ne lit pas le contenu des fichiers métier.

Résultat :

```json
{
  "valid":true,
  "issues":[]
}
```

Exemple de validation négative :

```json
{
  "valid":false,
  "issues":[
    {
      "code":"INVALID_REFERENCE",
      "message":"Active version reference cannot be resolved",
      "path":"Scenes.Scene_A.Resources.Resource_A.ActiveVersion"
    }
  ]
}
```

Le résultat contient les problèmes détectés sous forme de `ValidationIssue`.

Une validation négative constitue un résultat métier et non une erreur de protocole.

---

#### ROUTE API : `exit`

Termine proprement le processus.

Paramètres :

```json
{}
```

Paramètre facultatif :

| Champ | Type | Défaut |
| --- | --- | --- |
| discardChanges | booléen | false |

Si le projet possède des modifications non sauvegardées, la commande échoue avec `UNSAVED_CHANGES`, sauf si `discardChanges` vaut `true`.

Le programme ne sauvegarde jamais implicitement le projet.

Résultat :

```json
{}
```

La réponse doit être écrite et flushée avant la terminaison du processus.

Cette commande ne nécessite aucun projet chargé.

---

### 14.2 Commandes de projet

#### ROUTE API : `projectGet`

Retourne les informations générales du projet courant.

Paramètres :

```json
{}
```

Résultat :

```text
Project
```

---

#### ROUTE API : `projectUpdate`

Modifie les informations générales du projet.

Paramètres :

```json
{
  "name":"Updated project name",
  "description":"Updated project description"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| name | chaîne non vide | Non |
| description | chaîne | Non |

Au moins un champ doit être fourni.

Les autres propriétés du projet restent inchangées.

Résultat :

```text
Project
```

---

### 14.3 Commandes de scènes

#### ROUTE API : `sceneGetAll`

Retourne toutes les scènes du projet.

Paramètres :

```json
{}
```

Résultat :

```text
Scene[]
```

Un projet ne possédant aucune scène retourne :

```json
[]
```

---

#### ROUTE API : `sceneGet`

Retourne une scène.

Paramètres :

```json
{
  "id":"scene:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Résultat :

```text
Scene
```

---

#### ROUTE API : `sceneCreate`

Crée une scène dans le projet courant.

Paramètres :

```json
{
  "name":"Building A",
  "description":"Main reactor building"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| name | chaîne non vide | Oui | - |
| description | chaîne | Non | "" |

Comportement :

* génère un identifiant persistant ;
* génère un identifiant de session ;
* crée la collection AAS représentant la scène ;
* initialise ses dates ;
* initialise une collection de ressources vide ;
* ajoute la scène au projet ;
* met à jour les index.

Aucun répertoire physique n'est créé.

Résultat :

```text
Scene
```

---

#### ROUTE API : `sceneUpdate`

Modifie les informations d'une scène.

Paramètres :

```json
{
  "id":"scene:1",
  "name":"Updated building name",
  "description":"Updated building description"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |
| name | chaîne non vide | Non |
| description | chaîne | Non |

Au moins un champ modifiable doit être fourni.

Résultat :

```text
Scene
```

---

#### ROUTE API : `sceneDelete`

Supprime une scène vide.

Paramètres :

```json
{
  "id":"scene:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Une scène possédant au moins une ressource ne peut pas être supprimée.

La commande échoue alors avec :

```text
SCENE_NOT_EMPTY
```

La commande doit également vérifier qu'aucune référence native conservée ne dépend de la scène supprimée.

La suppression ne concerne que le manifeste AAS.

Aucun répertoire ni fichier physique n'est supprimé.

Résultat :

```json
{}
```

---

### 14.4 Commandes de ressources

#### ROUTE API : `resourceGetAll`

Retourne les ressources du projet ou d'une scène.

Paramètres :

```json
{}
```

Ou, pour filtrer les ressources :

```json
{
  "sceneId":"scene:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| sceneId | SessionId | Non |

En l'absence de `sceneId`, toutes les ressources du projet sont retournées.

Résultat :

```text
Resource[]
```

---

#### ROUTE API : `resourceGet`

Retourne une ressource.

Paramètres :

```json
{
  "id":"resource:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Résultat :

```text
Resource
```

---

#### ROUTE API : `resourceCreate`

Crée une ressource dans une scène.

Paramètres :

```json
{
  "sceneId":"scene:1",
  "name":"Radiation Field",
  "description":"Monte Carlo simulation result",
  "type":"RADIATION_FIELD"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| sceneId | SessionId | Oui | - |
| name | chaîne non vide | Oui | - |
| description | chaîne | Non | "" |
| type | ResourceType | Oui | - |

Comportement :

* vérifie l'existence de la scène ;
* génère les identifiants de la ressource ;
* crée sa représentation AAS ;
* initialise une collection de versions vide ;
* initialise la version active à `null` ;
* initialise ses dates ;
* met à jour les index.

Résultat :

```text
Resource
```

---

#### ROUTE API : `resourceUpdate`

Modifie les métadonnées descriptives d'une ressource.

Paramètres :

```json
{
  "id":"resource:1",
  "name":"Updated resource name",
  "description":"Updated resource description"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |
| name | chaîne non vide | Non |
| description | chaîne | Non |

Au moins un champ modifiable doit être fourni.

Le type, la scène propriétaire et les versions ne sont pas modifiables par cette commande.

Résultat :

```text
Resource
```

---

#### ROUTE API : `resourceDelete`

Supprime une ressource ne possédant aucune version.

Paramètres :

```json
{
  "id":"resource:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Une ressource possédant au moins une version ne peut pas être supprimée.

La commande échoue alors avec :

```text
RESOURCE_HAS_VERSIONS
```

La commande vérifie également l'absence de références natives conservées vers cette ressource.

Aucun fichier physique n'est supprimé.

Résultat :

```json
{}
```

---

#### ROUTE API : `resourceVerify`

Vérifie les fichiers référencés par une ressource.

Paramètres :

```json
{
  "id":"resource:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |
| versionId | SessionId | Non |

Lorsque `versionId` est absent, toutes les versions de la ressource sont vérifiées.

Lorsque `versionId` est fourni, seule cette version est vérifiée.

La version doit appartenir à la ressource indiquée.

Résultat :

```text
ResourceVerification
```

Exemple :

```json
{
  "resourceId":"resource:1",
  "valid":false,
  "versions":[
    {
      "versionId":"version:1",
      "valid":false,
      "files":[
        {
          "path":"resources/model.ifc",
          "status":"MISSING",
          "expectedSize":123456,
          "actualSize":null,
          "expectedSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "actualSha256":null
        }
      ]
    }
  ]
}
```

Un fichier absent ou corrompu constitue un résultat de vérification négatif.

Il ne doit pas provoquer une erreur JSONL globale de la commande.

La commande ne modifie pas le projet.

---

#### ROUTE API : `resourceVerifyAll`

Vérifie les fichiers des ressources du projet.

Paramètres :

```json
{}
```

Paramètre facultatif :

| Champ | Type | Obligatoire |
| --- | --- | --- |
| sceneId | SessionId | Non |

Lorsque `sceneId` est fourni, la vérification est limitée à cette scène.

Toutes les versions des ressources concernées sont vérifiées, y compris les versions inactives.

Résultat :

```json
{
  "valid":true,
  "resources":[]
}
```

Le champ `resources` contient un tableau de `ResourceVerification`.

La valeur globale `valid` est vraie lorsque toutes les ressources vérifiées possèdent `valid:true`.

---

### 14.5 Commandes de versions

#### ROUTE API : `versionGetAll`

Retourne les versions d'une ressource.

Paramètres :

```json
{
  "resourceId":"resource:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| resourceId | SessionId | Oui |

Les versions sont retournées par numéro croissant.

Résultat :

```text
Version[]
```

---

#### ROUTE API : `versionGet`

Retourne une version.

Paramètres :

```json
{
  "id":"version:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Résultat :

```text
Version
```

---

#### ROUTE API : `versionCreate`

Crée une nouvelle version d'une ressource.

Paramètres :

```json
{
  "resourceId":"resource:1",
  "description":"Initial radiation field",
  "createdBy":"Quentin",
  "files":[
    {
      "path":"scenes/building-a/radiation/field-v1.mhd",
      "contentType":"application/octet-stream",
      "role":"HEADER"
    },
    {
      "path":"scenes/building-a/radiation/field-v1.raw",
      "contentType":"application/octet-stream",
      "role":"VOLUME"
    }
  ]
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| resourceId | SessionId | Oui | - |
| description | chaîne | Non | "" |
| createdBy | chaîne non vide ou null | Non | null |
| files | FileInput[] non vide | Oui | - |

Comportement :

* vérifie l'existence de la ressource ;
* valide tous les paramètres ;
* valide tous les chemins ;
* vérifie l'existence de tous les fichiers ;
* vérifie leur accessibilité ;
* refuse les fichiers dupliqués dans la version ;
* calcule leur taille ;
* calcule leur empreinte SHA-256 ;
* vérifie l'absence de conflit avec les chemins des versions existantes ;
* génère les identifiants de la version ;
* attribue le numéro de version suivant ;
* initialise sa date de création ;
* crée les éléments AAS correspondants ;
* initialise `sealed` à `false` ;
* conserve la version active précédente ;
* met à jour les index.

La version n'est créée qu'après validation réussie de tous ses fichiers.

Si un fichier est invalide, aucun élément correspondant à la nouvelle version ne doit être ajouté au modèle.

Le programme ne copie aucun fichier.

Le programme ne modifie aucun fichier.

Résultat :

```text
Version
```

---

#### ROUTE API : `versionActivate`

Sélectionne la version active d'une ressource.

Paramètres :

```json
{
  "id":"version:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Comportement :

* vérifie l'existence de la version ;
* vérifie l'intégrité de tous ses fichiers ;
* vérifie ses relations de provenance ;
* vérifie le verrouillage de ses dépendances ;
* remplace la référence ActiveVersion ;
* définit `Sealed` à `true` ;
* met à jour les dates et les index.

L'ancienne version active reste conservée.

Son état `sealed` reste inchangé.

Si la version est déjà active et valide, la commande réussit sans modifier le modèle.

Si la version échoue à la vérification physique, la commande retourne :

```text
FILE_INTEGRITY_ERROR
```

Résultat :

```text
Version
```

La version retournée possède :

```json
{
  "active":true,
  "sealed":true
}
```

Ces deux champs font partie de la structure Version complète.

---

### 14.6 Commandes de relations

#### ROUTE API : `relationshipGetAll`

Retourne les relations du projet.

Paramètres :

```json
{}
```

Paramètres facultatifs :

| Champ | Type |
| --- | --- |
| sourceId | SessionId |
| targetId | SessionId |

Lorsque `sourceId` est fourni, seules les relations émises par cette version sont retournées.

Lorsque `targetId` est fourni, seules les relations pointant vers cette version sont retournées.

Lorsque les deux paramètres sont fournis, les deux conditions doivent être satisfaites.

Résultat :

```text
Relationship[]
```

---

#### ROUTE API : `relationshipGet`

Retourne une relation.

Paramètres :

```json
{
  "id":"relationship:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

Résultat :

```text
Relationship
```

---

#### ROUTE API : `relationshipCreate`

Crée une relation entre deux versions.

Paramètres :

```json
{
  "sourceId":"version:3",
  "targetId":"version:1",
  "type":"http://www.w3.org/ns/prov#wasDerivedFrom"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| sourceId | SessionId | Oui |
| targetId | SessionId | Oui |
| type | URI absolue | Oui |

Comportement :

* vérifie l'existence des versions ;
* vérifie leur type ;
* vérifie que la version source n'est pas verrouillée ;
* vérifie que la version cible est verrouillée ;
* vérifie l'unicité de la relation ;
* vérifie l'absence de cycle ;
* génère les identifiants de la relation ;
* crée le RelationshipElement natif ;
* ajoute la relation au sous-modèle Provenance ;
* met à jour les index.

Résultat :

```text
Relationship
```

---

#### ROUTE API : `relationshipUpdate`

Modifie une relation existante.

Paramètres :

```json
{
  "id":"relationship:1",
  "targetId":"version:2",
  "type":"http://www.w3.org/ns/prov#wasDerivedFrom"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |
| targetId | SessionId | Non |
| type | URI absolue | Non |

Au moins un champ modifiable doit être fourni.

La version source ne peut pas être modifiée.

La modification est autorisée uniquement si la version source n'est pas verrouillée.

La nouvelle relation doit satisfaire toutes les contraintes de création.

La vérification d'unicité et de cycle est effectuée sur le graphe résultant de la modification.

Résultat :

```text
Relationship
```

---

#### ROUTE API : `relationshipDelete`

Supprime une relation.

Paramètres :

```json
{
  "id":"relationship:1"
}
```

| Champ | Type | Obligatoire |
| --- | --- | --- |
| id | SessionId | Oui |

La suppression est autorisée uniquement si la version source n'est pas verrouillée.

La commande doit vérifier l'absence de références natives conservées vers cette relation.

Les versions source et cible restent inchangées.

Aucun fichier physique n'est supprimé.

Résultat :

```json
{}
```

---

### 14.7 Commandes de provenance

#### ROUTE API : `provenanceGetAncestors`

Retourne les antécédents d'une version.

Paramètres :

```json
{
  "id":"version:3"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| id | SessionId | Oui | - |
| recursive | booléen | Non | true |

Lorsque `recursive` vaut `false`, seules les dépendances directes sont retournées.

Lorsque `recursive` vaut `true`, toutes les dépendances transitives sont retournées.

Résultat :

```text
ProvenanceTraversal
```

Exemple :

```json
{
  "rootId":"version:3",
  "versionIds":[
    "version:2",
    "version:1"
  ],
  "relationshipIds":[
    "relationship:2",
    "relationship:1"
  ]
}
```

---

#### ROUTE API : `provenanceGetDescendants`

Retourne les descendants d'une version.

Paramètres :

```json
{
  "id":"version:1"
}
```

| Champ | Type | Obligatoire | Défaut |
| --- | --- | --- | --- |
| id | SessionId | Oui | - |
| recursive | booléen | Non | true |

Lorsque `recursive` vaut `false`, seuls les descendants directs sont retournés.

Lorsque `recursive` vaut `true`, tous les descendants transitifs sont retournés.

Résultat :

```text
ProvenanceTraversal
```

---

#### ROUTE API : `provenanceGetOutdated`

Retourne les versions actives potentiellement obsolètes.

Paramètres :

```json
{}
```

Paramètre facultatif :

| Champ | Type |
| --- | --- |
| sceneId | SessionId |

Lorsque `sceneId` est fourni, seuls les résultats concernant les ressources de cette scène sont retournés.

L'analyse des dépendances continue néanmoins à travers toutes les scènes du projet.

Comportement :

* récupère toutes les versions actives concernées ;
* parcourt leurs dépendances directes et transitives ;
* compare chaque dépendance à la version active de sa ressource ;
* identifie les différences ;
* retourne les versions actives présentant au moins une différence.

Résultat :

```text
OutdatedVersion[]
```

Exemple :

```json
[
  {
    "versionId":"version:3",
    "resourceId":"resource:2",
    "sceneId":"scene:1",
    "reasons":[
      {
        "dependencyResourceId":"resource:1",
        "requiredVersionId":"version:1",
        "activeVersionId":"version:2"
      }
    ]
  }
]
```

Cette commande ne vérifie pas l'intégrité physique des fichiers.

Cette commande ne modifie pas le modèle.

---

## 15. Suppression

### 15.1 Principes généraux

Les commandes de suppression concernent exclusivement le modèle AAS.

Le programme ne doit jamais supprimer :

* un fichier IFC ;
* un fichier RAW ;
* un fichier MHD ;
* un fichier GDML ;
* un record JSON ;
* un répertoire de ressources ;
* une ancienne version physique.

### 15.2 Conservation de l'historique

Une version créée ne peut pas être supprimée.

Une ressource possédant des versions ne peut pas être supprimée.

Une scène possédant des ressources ne peut pas être supprimée.

Une relation appartenant à la provenance d'une version verrouillée ne peut pas être supprimée.

Ces restrictions empêchent les suppressions accidentelles de l'historique référencé.

Le programme ne fournit pas de mécanisme de purge ou de garbage collection dans sa première version.

### 15.3 Références

Une suppression autorisée ne doit laisser aucune référence gérée invalide.

Lorsqu'un élément natif conservé référence un objet devant être supprimé, la commande doit être refusée avec :

```text
ENTITY_REFERENCED
```

La suppression implicite d'éléments natifs non gérés est interdite.

---

## 16. Codes d'erreur

### 16.1 Erreurs de protocole

| Code | Description |
| --- | --- |
| INVALID_JSON | La requête ne contient pas un objet JSON valide. |
| UNKNOWN_COMMAND | Le nom de commande est inconnu. |
| INVALID_PARAMETERS | Les paramètres ne respectent pas la spécification. |

### 16.2 Erreurs de session

| Code | Description |
| --- | --- |
| NO_MODEL_LOADED | Aucun projet n'est chargé. |
| UNSAVED_CHANGES | La session possède des modifications non sauvegardées. |

Les commandes suivantes ne nécessitent pas de modèle chargé :

```text
help
getCapabilities
create
load
exit
```

Toutes les autres commandes nécessitent un projet chargé.

### 16.3 Erreurs AAS

| Code | Description |
| --- | --- |
| AAS_PARSE_ERROR | Le document AAS ne peut pas être désérialisé. |
| AAS_VALIDATION_ERROR | Le modèle ne respecte pas le métamodèle supporté. |
| UNSUPPORTED_METAMODEL | Le métamodèle utilisé n'est pas supporté. |
| UNSUPPORTED_FORMAT | Le format du document n'est pas supporté. |
| UNSUPPORTED_PROFILE | Le profil métier est absent ou incompatible. |
| PROFILE_VALIDATION_ERROR | Le document ne respecte pas les contraintes du profil. |
| INVALID_REFERENCE | Une référence interne obligatoire est invalide. |
| AAS_WRITE_ERROR | Le manifeste ne peut pas être sauvegardé. |

### 16.4 Erreurs de fichiers

| Code | Description |
| --- | --- |
| FILE_NOT_FOUND | Le fichier demandé est absent. |
| FILE_ALREADY_EXISTS | Le fichier de destination existe déjà. |
| DIRECTORY_NOT_FOUND | Le répertoire nécessaire est absent. |
| FILE_READ_ERROR | Le fichier ne peut pas être lu. |
| INVALID_FILE_PATH | Le chemin du fichier est invalide. |
| FILE_VERSION_CONFLICT | Un chemin référence plusieurs contenus incompatibles. |
| FILE_INTEGRITY_ERROR | Un fichier ne correspond pas à sa version enregistrée. |
| FILE_CHANGED_DURING_READ | Un fichier a été modifié pendant sa lecture. |
| SAVE_DIRECTORY_MISMATCH | La destination modifie le répertoire de référence du projet. |

### 16.5 Erreurs d'entités

| Code | Description |
| --- | --- |
| ENTITY_NOT_FOUND | L'identifiant fourni ne correspond à aucun objet de la session. |
| INVALID_ENTITY_TYPE | L'objet identifié ne possède pas le type attendu. |
| ENTITY_REFERENCED | Une référence existante empêche la suppression. |
| SCENE_NOT_EMPTY | La scène contient encore des ressources. |
| RESOURCE_HAS_VERSIONS | La ressource possède des versions historiques. |
| INVALID_RELATION | Les extrémités ou la sémantique de la relation sont invalides. |
| DUPLICATE_RELATION | Une relation identique existe déjà. |
| PROVENANCE_CYCLE | La relation introduit un cycle. |
| VERSION_SEALED | La provenance de la version source est verrouillée. |
| DEPENDENCY_NOT_SEALED | Une dépendance n'est pas verrouillée. |

### 16.6 Erreurs internes

```text
INTERNAL_ERROR
```

Cette erreur représente une erreur inattendue de l'implémentation.

Les détails techniques peuvent être écrits sur `stderr`.

### 16.7 Détails des erreurs

Les champs de `error.details` peuvent notamment contenir :

```text
id
path
field
expectedType
actualType
expectedSize
actualSize
expectedSha256
actualSha256
issues
```

Le champ `details` doit toujours être un objet JSON.

Les informations supplémentaires doivent être pertinentes pour l'erreur concernée.

### 16.8 Ordre de validation

Les requêtes sont validées dans l'ordre suivant :

1. Validité JSON.
2. Structure de la requête.
3. Existence de la commande.
4. Structure et types des paramètres.
5. Présence d'une session si nécessaire.
6. Résolution des identifiants.
7. Contraintes métier.
8. Opérations sur les fichiers.
9. Mutation du modèle.

Le programme ne doit pas modifier le modèle avant la validation des contraintes applicables.

---

## 17. Persistance et intégrité des mutations

### 17.1 État dirty

Le programme conserve un état indiquant si le projet possède des modifications non sauvegardées.

La valeur `dirty` devient vraie :

* après une création de projet ;
* après une mutation effective du modèle.

La valeur `dirty` devient fausse :

* après un chargement réussi ;
* après une sauvegarde réussie.

Les commandes de lecture ne modifient pas cet état.

### 17.2 Sauvegarde explicite

Aucune commande métier ne sauvegarde automatiquement le projet.

La sauvegarde est exclusivement effectuée par :

```text
save
```

Le programme ne sauvegarde pas automatiquement :

* après une modification ;
* après une activation de version ;
* avant un chargement ;
* lors de la terminaison ;
* lors de la fermeture de stdin.

### 17.3 Sauvegarde atomique

La sauvegarde doit utiliser un fichier temporaire situé dans le même répertoire que la destination.

Le remplacement du fichier final doit utiliser un mécanisme atomique adapté au système d'exploitation.

Si l'écriture du fichier temporaire échoue, le fichier original doit rester intact.

Le fichier temporaire doit être supprimé après un échec lorsque cette suppression est possible.

Le programme ne doit jamais supprimer préalablement le fichier original pour permettre son remplacement.

La sauvegarde atomique ne constitue pas une garantie absolue de durabilité face à une panne matérielle.

### 17.4 Pré-validation des mutations

Toutes les commandes de création, modification et suppression doivent valider leurs paramètres et les contraintes métier avant la mutation.

Cela comprend notamment :

* les identifiants ;
* les types ;
* les références ;
* les chemins ;
* les fichiers ;
* les conflits de versions ;
* les règles de verrouillage ;
* les cycles de provenance.

Une erreur de validation ne doit provoquer aucune mutation du modèle.

### 17.5 Erreurs inattendues pendant une mutation

Les mutations doivent être conçues de manière à conserver un modèle cohérent en cas d'erreur.

Les opérations complexes doivent préparer leurs nouvelles structures avant leur insertion dans le modèle maître.

Si une mutation inattendue ne peut pas être annulée de manière fiable, la session doit être invalidée.

Le programme ne doit jamais sauvegarder un modèle dont la cohérence interne n'est plus garantie.

Le client doit pouvoir recharger le dernier manifeste sauvegardé.

### 17.6 Concurrence

Le programme exécute une seule commande à la fois.

Le programme ne fournit aucun mécanisme de verrouillage distribué.

Il ne coordonne pas plusieurs processus accédant au même manifeste.

L'application cliente doit garantir :

* qu'un seul processus possède les droits d'écriture sur un projet donné ;
* que les fichiers métier ne sont pas modifiés pendant leur enregistrement ou leur vérification ;
* que les sauvegardes concurrentes sont empêchées.

---

## 18. Structuration du code C++

### 18.1 Fichiers du projet

```text
aas-cli/
├── CMakeLists.txt
├── README.md
├── LICENSE
├── doc.md
├── build.md
├── .gitignore
├── cmake/
├── src/
│   ├── main.cpp
│   ├── protocol.hpp
│   ├── project.hpp
│   ├── scene.hpp
│   ├── resource.hpp
│   ├── version.hpp
│   ├── relationship.hpp
│   ├── provenance.hpp
│   ├── file.hpp
│   ├── profile.hpp
│   └── spec.md
└── tests/
    ├── requirements.txt
    ├── run_all.py
    ├── test_protocol.py
    ├── test_session.py
    ├── test_identifiers.py
    ├── test_project.py
    ├── test_scenes.py
    ├── test_resources.py
    ├── test_versions.py
    ├── test_files.py
    ├── test_relationships.py
    ├── test_provenance.py
    ├── test_validation.py
    ├── test_persistence.py
    ├── test_robustness.py
    ├── test_integration.py
    └── test_performance.py
```

### 18.2 Règles générales

Le programme respecte les conventions de structuration utilisées dans `ifc-cli`.

Les classes métier sont directement définies dans les fichiers `.hpp`.

`main.cpp` constitue l'unique fichier source `.cpp` propre à l'exécutable.

Les bibliothèques externes ne sont pas concernées par cette restriction.

Le namespace principal du programme est :

```cpp
namespace aas_editor
```

Les noms des classes utilisent PascalCase.

Les noms des méthodes utilisent camelCase.

Le code et les commentaires sont écrits en anglais.

Aucun fichier métier ne doit contenir de logique de lecture ou d'écriture JSONL.

### 18.3 Dépendances

Les dépendances principales sont :

* C++17 ;
* CMake 3.21 ou supérieur ;
* Eclipse AAS Core 3.1 C++ ;
* nlohmann/json ;
* OpenSSL Crypto.

Les fonctionnalités standard du C++ sont utilisées notamment pour :

* la gestion des fichiers ;
* la gestion des chemins ;
* la gestion des dates ;
* les conteneurs ;
* les algorithmes ;
* la gestion de la mémoire.

Le programme doit être compilable sur :

* Windows ;
* macOS ;
* Linux.

Les tests d'intégration utilisent Python.

Python ne constitue pas une dépendance d'exécution du programme.

Les versions des dépendances doivent être fixées pour permettre des compilations reproductibles.

### 18.4 main.cpp

`main.cpp` contient :

```cpp
int main();
```

Ses responsabilités sont :

* instancier une unique instance de `AasProject` ;
* lire stdin ligne par ligne ;
* ignorer les lignes vides ;
* transmettre les requêtes à `JsonlProtocol` ;
* valider le nom exact de la commande ;
* valider les paramètres de chaque commande ;
* dispatcher les commandes ;
* intercepter les erreurs ;
* produire les réponses JSONL ;
* flusher stdout après chaque réponse ;
* écrire les logs techniques sur stderr ;
* terminer le processus après une commande exit valide.

`main.cpp` ne doit pas contenir :

* de logique de manipulation du métamodèle AAS ;
* de logique de provenance ;
* de logique de versionnement ;
* de calcul SHA-256 ;
* de logique de sauvegarde métier.

### 18.5 protocol.hpp

Ce fichier reprend les principes du protocole existant dans `ifc-cli`.

Il définit au minimum :

```text
ProtocolRequest
ProtocolError
ProtocolException
JsonlProtocol
```

`JsonlProtocol` expose les opérations suivantes :

```text
parseRequest
createSuccessResponse
createErrorResponse
serializeResponse
```

Ce fichier doit être indépendant du SDK AAS.

Il ne contient aucune logique métier.

### 18.6 project.hpp

Ce fichier définit la classe principale :

```text
AasProject
```

`AasProject` représente la session actuellement chargée.

Elle possède et contrôle :

* l'environnement AAS ;
* l'état de chargement ;
* le chemin du manifeste ;
* le répertoire de référence ;
* l'état dirty ;
* l'index des scènes ;
* l'index des ressources ;
* l'index des versions ;
* l'index des relations ;
* la génération des identifiants de session ;
* les correspondances entre identifiants et éléments natifs.

`AasProject` coordonne les opérations impliquant plusieurs catégories d'objets.

Elle expose les opérations métier correspondant aux commandes disponibles.

### 18.7 scene.hpp

Ce fichier définit :

```text
Scene
```

Une instance de `Scene` représente une scène indexée.

Ses responsabilités sont :

* accéder à la collection AAS native ;
* lire ses propriétés ;
* produire sa structure JSON ;
* modifier ses propriétés éditables ;
* fournir ses ressources associées.

La classe ne possède pas l'environnement AAS.

### 18.8 resource.hpp

Ce fichier définit :

```text
Resource
```

Ses responsabilités sont :

* accéder à la collection AAS native ;
* lire les métadonnées de la ressource ;
* produire sa structure JSON ;
* modifier ses propriétés descriptives ;
* fournir la liste des versions ;
* résoudre la référence vers la version active.

Elle ne doit pas modifier seule les index globaux.

### 18.9 version.hpp

Ce fichier définit :

```text
Version
```

Ses responsabilités sont :

* accéder à la collection AAS native ;
* lire les métadonnées de la version ;
* produire sa structure JSON ;
* fournir les références des fichiers ;
* exposer son numéro de version ;
* exposer son état actif ;
* exposer son état de verrouillage.

La création et l'activation sont coordonnées par `AasProject`.

### 18.10 relationship.hpp

Ce fichier définit :

```text
Relationship
```

Ses responsabilités sont :

* accéder au RelationshipElement natif ;
* lire les références source et cible ;
* lire l'identifiant sémantique ;
* produire sa structure JSON ;
* fournir les informations nécessaires à la résolution de la relation.

Les mutations doivent être coordonnées par `AasProject`.

### 18.11 provenance.hpp

Ce fichier contient la logique de parcours du graphe de provenance.

Il définit notamment les opérations conceptuelles :

```text
getAncestors
getDescendants
getOutdated
hasCycle
```

Il peut utiliser des index d'adjacence pour optimiser les parcours.

Il ne possède pas le modèle AAS.

Il ne doit pas modifier le modèle AAS.

Les index de provenance doivent être actualisés après chaque mutation des relations.

### 18.12 file.hpp

Ce fichier contient les opérations relatives aux fichiers externes.

Il définit notamment :

```text
FileInput
FileInfo
FileVerification
```

Il fournit les opérations conceptuelles suivantes :

```text
validateRelativePath
resolvePath
computeSha256
inspectFile
verifyFile
```

Le calcul SHA-256 doit utiliser une lecture par blocs.

Ce fichier ne doit pas interpréter les formats métier.

### 18.13 profile.hpp

Ce fichier centralise la représentation native du profil AAS.

Il contient notamment :

* les constantes sémantiques ;
* les noms des sous-modèles ;
* les noms des propriétés ;
* la version du profil ;
* les fonctions de création des éléments natifs ;
* les fonctions de validation du profil ;
* les fonctions de construction des ModelReference ;
* les fonctions de résolution des références ;
* la génération des idShort persistants.

Les autres fichiers ne doivent pas redéfinir indépendamment la structure persistante du profil.

### 18.14 Ownership C++

`AasProject` est l'unique propriétaire logique de l'environnement AAS chargé.

Les classes suivantes représentent des vues indexées :

```text
Scene
Resource
Version
Relationship
```

Les wrappers utilisent les mécanismes de références et de ownership fournis par le SDK AAS.

Ils ne doivent jamais conserver de référence utilisable vers un objet supprimé ou vers un environnement remplacé.

Lors d'un changement de session :

1. le nouvel environnement est préparé ;
2. sa conformité est vérifiée ;
3. ses index sont construits ;
4. les anciens wrappers sont invalidés ;
5. l'ancien environnement est libéré ;
6. la nouvelle session devient active.

### 18.15 Mise à jour des index

Les index doivent toujours correspondre au modèle natif.

Après toute mutation, les index concernés sont mis à jour avant l'émission de la réponse JSONL.

Les identifiants des objets non supprimés restent stables.

Une modification ne doit pas entraîner une régénération globale des identifiants de session.

### 18.16 Gestion interne des erreurs

Les erreurs métier peuvent être représentées par une exception dédiée contenant :

```text
code
message
details
```

`main.cpp` intercepte ces exceptions et utilise `JsonlProtocol` pour produire les réponses normalisées.

Les exceptions inattendues sont converties en `INTERNAL_ERROR`.

Les erreurs récupérables ne doivent pas entraîner la terminaison du processus.

### 18.17 Absence de comportement implicite

L'implémentation ne doit ajouter aucun comportement non décrit dans cette spécification.

Elle ne doit notamment pas :

* créer automatiquement une scène manquante ;
* créer automatiquement une ressource manquante ;
* activer automatiquement une version ;
* convertir automatiquement les paramètres ;
* corriger silencieusement une référence ;
* modifier une version historique ;
* sauvegarder automatiquement le projet ;
* télécharger un fichier ;
* créer un répertoire de ressources ;
* copier un fichier ;
* supprimer un fichier physique ;
* interpréter le contenu d'un fichier métier.

---

## 19. Tests

### 19.1 Principes

Les tests d'intégration doivent piloter l'exécutable exclusivement à travers son interface JSONL.

Les tests ne doivent pas dépendre directement des classes internes du programme pour vérifier le comportement de l'API.

Les fichiers de tests sont générés dans des répertoires temporaires.

Les tests ne doivent pas modifier les fichiers du dépôt.

### 19.2 Protocole

Les tests doivent notamment vérifier :

* les requêtes JSON valides ;
* les requêtes JSON invalides ;
* les champs obligatoires ;
* les champs supplémentaires ;
* les clés dupliquées ;
* les types invalides ;
* les commandes inconnues ;
* la casse des commandes ;
* les identifiants de corrélation ;
* l'absence de sorties parasites ;
* la récupération après une erreur ;
* la terminaison du processus.

### 19.3 Sessions

Les tests doivent vérifier :

* la création d'un projet ;
* le chargement d'un projet ;
* les opérations sans projet chargé ;
* les changements de session ;
* l'invalidation des anciens identifiants ;
* la conservation de la session après un chargement échoué ;
* la protection des modifications non sauvegardées ;
* l'état dirty.

### 19.4 Projets et scènes

Les tests doivent vérifier :

* les métadonnées du projet ;
* la création de scènes ;
* les modifications partielles ;
* la stabilité des identifiants ;
* la présence des scènes après rechargement ;
* la suppression d'une scène vide ;
* le refus de supprimer une scène non vide.

### 19.5 Ressources

Les tests doivent vérifier :

* la création de ressources ;
* les types personnalisés ;
* le filtrage par scène ;
* les mises à jour descriptives ;
* la conservation du type ;
* la suppression des ressources sans version ;
* le refus de suppression des ressources historiques.

### 19.6 Versions

Les tests doivent vérifier :

* la création de versions ;
* la numérotation automatique ;
* la gestion des ressources multifichiers ;
* l'absence d'activation implicite ;
* l'activation explicite ;
* la réactivation d'une ancienne version ;
* le verrouillage définitif ;
* la conservation des anciennes versions ;
* l'absence de mutation après une création échouée.

### 19.7 Fichiers

Les tests doivent vérifier :

* la résolution des chemins relatifs ;
* le rejet des chemins absolus ;
* le rejet des traversées de répertoires ;
* le rejet des chemins utilisant des liens symboliques ;
* le calcul SHA-256 ;
* les fichiers vides ;
* les fichiers volumineux ;
* les fichiers absents ;
* les fichiers modifiés ;
* les conflits de chemins entre versions ;
* la conservation des fichiers physiques après suppression d'objets.

### 19.8 Relations

Les tests doivent vérifier :

* la création des relations ;
* les relations inter-scènes ;
* les relations entre versions d'une même ressource ;
* le rejet des relations dupliquées ;
* le rejet des relations réflexives ;
* le rejet des cycles ;
* le rejet des dépendances non verrouillées ;
* la modification des relations éditables ;
* la suppression des relations éditables ;
* le verrouillage définitif des relations historiques.

### 19.9 Provenance

Les tests doivent vérifier :

* les dépendances directes ;
* les dépendances transitives ;
* les descendants directs ;
* les descendants transitifs ;
* les graphes comportant plusieurs branches ;
* l'absence de résultats dupliqués ;
* l'identification des versions obsolètes ;
* la propagation de l'obsolescence ;
* les dépendances inter-scènes ;
* la disparition d'une obsolescence après restauration d'une version compatible.

### 19.10 Validation AAS

Les tests doivent vérifier :

* la conformité au métamodèle AAS ;
* la conformité au profil métier ;
* les identifiants persistants ;
* les références natives ;
* les propriétés typées ;
* la résolution des versions actives ;
* la sérialisation des URI relatives ;
* la conservation des éléments natifs supplémentaires.

La validation des fichiers produits doit également être réalisée avec un outil de validation AAS indépendant du code métier lorsque cela est possible.

### 19.11 Persistance

Les tests doivent vérifier :

* la sauvegarde ;
* le rechargement ;
* la conservation des identifiants persistants ;
* la conservation des relations ;
* la conservation des versions actives ;
* la conservation des états de verrouillage ;
* la conservation des métadonnées de fichiers ;
* la sauvegarde vers un autre nom dans le même répertoire ;
* le refus d'une sauvegarde changeant le répertoire de référence ;
* la conservation du fichier original après un échec de sauvegarde.

### 19.12 Robustesse

Les tests doivent vérifier :

* les paramètres invalides ;
* les références invalides ;
* les fichiers AAS incompatibles ;
* les fichiers AAS corrompus ;
* les erreurs de lecture ;
* les erreurs de sauvegarde ;
* les tentatives de modification de données immuables ;
* les erreurs survenant après plusieurs commandes valides.

Une requête rejetée pendant sa validation ne doit modifier ni le modèle ni les index.

### 19.13 Performances

Les tests de performances doivent notamment mesurer :

* le temps de démarrage ;
* le temps de chargement ;
* le temps de sauvegarde ;
* la consommation mémoire ;
* le temps de récupération des scènes ;
* le temps de récupération des ressources ;
* le temps de calcul SHA-256 ;
* le temps de parcours du graphe de provenance.

Les scénarios doivent inclure des projets possédant un grand nombre de scènes, ressources, versions et relations.

Les résultats sont informatifs.

Le programme ne fournit aucune garantie temps réel.

---

## 20. Exemple d'intégration complet

### 20.1 Démarrage

```bash
./build/aas-cli
```

Le processus attend les requêtes JSONL sur stdin.

Les fichiers référencés dans les exemples suivants doivent avoir été créés préalablement par l'application cliente.

### 20.2 Création du projet

```json
{"id":"1","command":"create","params":{"path":"./project.aas.json","name":"Ignalina NPP Decommissioning"}}
```

### 20.3 Création d'une scène

```json
{"id":"2","command":"sceneCreate","params":{"name":"Building A"}}
```

### 20.4 Création d'une ressource IFC

```json
{"id":"3","command":"resourceCreate","params":{"sceneId":"scene:1","name":"Building Model","type":"IFC"}}
```

### 20.5 Enregistrement du modèle IFC

```json
{"id":"4","command":"versionCreate","params":{"resourceId":"resource:1","files":[{"path":"scenes/building-a/ifc/building-v1.ifc","contentType":"application/octet-stream","role":"MODEL"}]}}
```

### 20.6 Activation du modèle IFC

```json
{"id":"5","command":"versionActivate","params":{"id":"version:1"}}
```

### 20.7 Création d'un champ de radiation

```json
{"id":"6","command":"resourceCreate","params":{"sceneId":"scene:1","name":"Radiation Field","type":"RADIATION_FIELD"}}
```

### 20.8 Enregistrement des fichiers RAW et MHD

```json
{"id":"7","command":"versionCreate","params":{"resourceId":"resource:2","files":[{"path":"scenes/building-a/radiation/field-v1.mhd","contentType":"application/octet-stream","role":"HEADER"},{"path":"scenes/building-a/radiation/field-v1.raw","contentType":"application/octet-stream","role":"VOLUME"}]}}
```

### 20.9 Association de la provenance

```json
{"id":"8","command":"relationshipCreate","params":{"sourceId":"version:2","targetId":"version:1","type":"http://www.w3.org/ns/prov#wasDerivedFrom"}}
```

### 20.10 Activation du champ de radiation

```json
{"id":"9","command":"versionActivate","params":{"id":"version:2"}}
```

### 20.11 Création d'un record JSON

```json
{"id":"10","command":"resourceCreate","params":{"sceneId":"scene:1","name":"Dose Assessment","type":"DOSE_ASSESSMENT"}}
```

### 20.12 Enregistrement du record

```json
{"id":"11","command":"versionCreate","params":{"resourceId":"resource:3","files":[{"path":"scenes/building-a/records/dose-v1.json","contentType":"application/json","role":"RESULT"}]}}
```

### 20.13 Association du résultat au champ de radiation

```json
{"id":"12","command":"relationshipCreate","params":{"sourceId":"version:3","targetId":"version:2","type":"http://www.w3.org/ns/prov#wasDerivedFrom"}}
```

### 20.14 Activation du résultat

```json
{"id":"13","command":"versionActivate","params":{"id":"version:3"}}
```

### 20.15 Création d'une nouvelle version IFC

```json
{"id":"14","command":"versionCreate","params":{"resourceId":"resource:1","files":[{"path":"scenes/building-a/ifc/building-v2.ifc","contentType":"application/octet-stream","role":"MODEL"}]}}
```

### 20.16 Relation avec la version précédente

```json
{"id":"15","command":"relationshipCreate","params":{"sourceId":"version:4","targetId":"version:1","type":"http://www.w3.org/ns/prov#wasRevisionOf"}}
```

### 20.17 Activation du nouveau modèle

```json
{"id":"16","command":"versionActivate","params":{"id":"version:4"}}
```

### 20.18 Analyse des dépendances

```json
{"id":"17","command":"provenanceGetOutdated","params":{}}
```

Dans cet exemple, le champ de radiation et l'estimation dosimétrique sont potentiellement obsolètes puisqu'ils dépendent de la première version IFC.

La nouvelle version IFC est également signalée comme dépendant d'une version inactive si sa relation `wasRevisionOf` est présente.

Cette conséquence résulte de la convention selon laquelle toutes les relations sont interprétées comme des dépendances.

Le client doit distinguer les relations de filiation historique des dépendances opérationnelles lors de l'interprétation de ces résultats.

### 20.19 Vérification des ressources

```json
{"id":"18","command":"resourceVerifyAll","params":{}}
```

### 20.20 Validation du projet

```json
{"id":"19","command":"validate","params":{}}
```

### 20.21 Sauvegarde

```json
{"id":"20","command":"save","params":{"path":"./project.aas.json"}}
```

### 20.22 Terminaison

```json
{"id":"21","command":"exit","params":{}}
```

Les identifiants de session utilisés dans cet exemple sont illustratifs.

Une application cliente réelle doit récupérer les identifiants retournés par chaque réponse avant de construire les requêtes suivantes.

---

## 21. Limitations de la première version

La première version ne fournit pas :

* d'édition générique du métamodèle AAS ;
* de gestion de plusieurs projets par processus ;
* de références vers d'autres fichiers AAS ;
* de prise en charge AASX ;
* de prise en charge XML ;
* de serveur HTTP ;
* de connexion directe à DTXS ;
* de téléchargement de fichiers ;
* de stockage cloud ;
* de notifications asynchrones ;
* de traitement parallèle des commandes ;
* de gestion des utilisateurs ;
* de contrôle des accès ;
* de signature électronique ;
* de journal d'audit immuable ;
* de transactions multi-commandes ;
* de snapshots globaux du projet ;
* de restauration intégrale d'états historiques du projet ;
* de purge des versions historiques ;
* de déplacement des ressources entre scènes ;
* de hiérarchie de scènes ;
* de moteur RDF ou OWL ;
* de moteur d'inférence sémantique ;
* d'interprétation des fichiers métier.

La conservation des versions et de leurs relations permet de retracer la provenance des artefacts.

Elle ne permet pas, à elle seule, de reconstruire toutes les configurations historiques du projet.

La gestion des snapshots globaux pourra être introduite ultérieurement.

---

## 22. Règles fondamentales

1. Un projet correspond à un unique fichier AAS.
2. Un processus gère un unique projet.
3. Toutes les scènes sont intégrées au manifeste du projet.
4. Le modèle AAS natif reste la source de vérité.
5. Les données métier restent externes.
6. Le contenu des fichiers métier est considéré comme opaque.
7. Le protocole JSONL est strict et normatif.
8. Toutes les commandes sont synchrones.
9. Chaque requête produit exactement une réponse.
10. Les identifiants de session sont opaques.
11. Les identifiants persistants sont immuables.
12. Les noms affichés ne constituent pas des identifiants.
13. Les références persistantes utilisent les mécanismes natifs AAS.
14. Une ressource appartient à une unique scène.
15. Une version appartient à une unique ressource.
16. Une version contient au moins un fichier.
17. Les métadonnées des versions sont immuables après création.
18. Les anciennes versions restent conservées.
19. La numérotation des versions est automatique.
20. Chaque ressource possède au maximum une version active.
21. L'activation d'une version est explicite.
22. La première activation verrouille définitivement sa provenance.
23. Une relation pointe exclusivement vers des versions.
24. Une dépendance doit être verrouillée.
25. Les relations inter-scènes sont autorisées.
26. Le graphe de provenance doit rester acyclique.
27. Les références de fichiers sont relatives au manifeste.
28. Les fichiers sont vérifiés par SHA-256.
29. Les fichiers volumineux sont lus par blocs.
30. Aucun fichier métier ne doit être modifié par le programme.
31. Aucun fichier métier ne doit être supprimé par le programme.
32. La sauvegarde du manifeste est explicite.
33. La sauvegarde du manifeste est atomique.
34. Les suppressions ne doivent invalider aucune référence conservée.
35. Les mutations doivent être pré-validées.
36. Seul main.cpp lit stdin et écrit sur stdout.
37. Les classes métier ne contiennent aucune logique JSONL.
38. AasProject est l'unique propriétaire logique du modèle chargé.
39. Le programme ne dépend d'aucun service réseau.
40. Aucun comportement implicite non documenté ne doit être ajouté.

---

## 23. Références

* Industrial Digital Twin Association - Specification of the Asset Administration Shell, Part 1: Metamodel, IDTA 01001, Version 3.1.2.
  https://industrialdigitaltwin.io/aas-specifications/IDTA-01001/v3.1.2/

* Eclipse AAS Core 3.1 C++.
  https://github.com/eclipse-aascw/aas-core3.1-cpp

* W3C PROV-O - The PROV Ontology.
  https://www.w3.org/TR/prov-o/

* JSON Lines.
  https://jsonlines.org/

* nlohmann/json.
  https://github.com/nlohmann/json

* OpenSSL.
  https://github.com/openssl/openssl

* IFC CLI - Protocol and implementation specification.
  https://github.com/qmisslin/ifc-cli/blob/main/src/spec.md

* DORADO - Digital Twins and Ontology for Robot Assisted Decommissioning Operations.
  https://www.dorado-project.eu/