# Déploiement local avec VirtualBox

## Prérequis

La machine qui exécute Terraform et l'agent Jenkins doit avoir :

- VirtualBox et `VBoxManage` accessibles dans le `PATH` ;
- Vagrant ;
- Terraform 1.4 ou plus récent ;
- Docker avec Docker Compose v2 ;
- Python 3.12 pour exécuter les tests backend, comme dans l'image Docker du backend.

Jenkins doit s'exécuter sur l'hôte VirtualBox, ou sur un agent qui peut utiliser VirtualBox et joindre son réseau host-only. Pour l'agent Windows, ajouter les répertoires de VirtualBox, Vagrant et Docker au `PATH` du compte qui exécute le service Jenkins, puis redémarrer ce service.

### Jenkins sur l'hôte Windows

La VM VirtualBox est la cible du déploiement, pas l'hôte d'exécution recommandé pour Jenkins. Le pipeline appelle Terraform et Vagrant pour piloter VirtualBox ; ces commandes doivent donc s'exécuter sur Windows, où VirtualBox est installé. Installer Jenkins sur Windows, puis vérifier que le compte de son service peut lancer `terraform`, `vagrant`, `VBoxManage` et `docker compose`.

Le compte du service Jenkins doit aussi avoir accès à Docker Desktop (moteur Linux démarré), ainsi qu'aux commandes `ssh`, `scp` et `tar` utilisées pour transférer l'application. Vérifier ces commandes dans l'environnement du service, pas seulement dans un terminal ouvert avec un autre compte. Si le `PATH` ou le compte de service est modifié, redémarrer Jenkins.

Conserver le workspace du job : Terraform et Vagrant y gardent l'état nécessaire entre le provisionnement et le déploiement. La configuration des identifiants Jenkins est décrite dans la section [Jenkins](#jenkins).

## Réseau et VM

Terraform utilise Vagrant avec le provider VirtualBox. La box Bento Ubuntu 24.04 `bento/ubuntu-24.04`, épinglée à la version `202510.26.0`, reçoit :

- 2 processeurs virtuels ;
- 4096 Mo de mémoire ;
- une interface NAT pour l'accès sortant ;
- une interface host-only à l'adresse fixe `192.168.185.10`.

L'adresse doit être libre et appartenir au réseau host-only configuré dans VirtualBox (par défaut `192.168.185.0/24` dans cet environnement, avec l'hôte en `192.168.185.1`). Depuis l'hôte, l'application est accessible à `http://192.168.185.10`. L'adresse n'est pas exposée sur le réseau public.

Vagrant installe Docker et Compose v2 au premier démarrage. Le compte SSH invité est `vagrant`; la clé publique Terraform est ajoutée à ses clés autorisées.

## Lancement manuel

Depuis la racine du dépôt, initialiser et valider Terraform :

```bash
terraform -chdir=terraform init
terraform -chdir=terraform validate
```

Appliquer la configuration avec une clé publique OpenSSH :

```bash
terraform -chdir=terraform apply -var="public_key=ssh-ed25519 AAAA... commentaire"
```

Vérifier l'adresse et l'utilisateur SSH :

```bash
terraform -chdir=terraform output -raw public_ip
terraform -chdir=terraform output -raw ssh_user
```

Pour supprimer la VM créée par cette configuration :

```bash
terraform -chdir=terraform destroy -var="public_key=ssh-ed25519 AAAA... commentaire"
```

Ne pas versionner la clé privée, les fichiers d'état Terraform ou le répertoire Vagrant local.

## Jenkins

L'agent doit conserver son workspace entre les exécutions : Terraform garde son état local sous `terraform/` et Vagrant garde l'identifiant de la VM dans `terraform/.vagrant/`. Ne pas nettoyer ces fichiers entre un provisionnement et un déploiement.

Créer les credentials Jenkins suivants :

| ID | Type Jenkins | Utilisation |
| --- | --- | --- |
| `vm-ssh-public-key` | Secret text | Clé publique OpenSSH correspondant à la clé privée de déploiement |
| `vm-ssh-key` | SSH Username with private key | Clé privée utilisée pour joindre la VM ; l'utilisateur SSH est fourni par `DEPLOY_VM_USER` |
| `llm-api-key` | Secret text | Clé API Gemini injectée dans l'environnement du service IA |
| `db-password` | Secret text | Mot de passe PostgreSQL injecté dans l'environnement de l'application |

Le service IA utilise par défaut le modèle `gemini-3.8-flash`. Le niveau gratuit Gemini est soumis à des quotas et ses conditions peuvent autoriser l'utilisation des requêtes pour améliorer les produits Google. Utiliser uniquement des données fictives ou anonymisées avec cette clé.

Dans le job multibranche, les étapes de provisionnement et de déploiement sont désactivées par défaut et ne s'exécutent que sur `main`.

Pour déployer sur une VM déjà existante, renseigner `DEPLOY_VM_IP` et `DEPLOY_VM_USER` dans le lancement avec paramètres, laisser `PROVISION_VM` décoché, puis cocher `DEPLOY`. Le pipeline se connecte directement à la cible SSH et ne dépend pas d'un état Terraform présent dans le workspace Jenkins. Les valeurs par défaut (`192.168.185.3` et `vboxuser`) correspondent à la VM existante de cet environnement.

Ne pas activer `PROVISION_VM` pour cette VM existante : cette étape exécute Terraform/Vagrant dans le workspace Jenkins avec l'adresse configurée dans `terraform/variables.tf` (`192.168.185.10` par défaut), et ne réutilise pas automatiquement la VM ni son état Vagrant manuel. L'activation de `PROVISION_VM` n'est nécessaire que si Jenkins doit provisionner la VM décrite par cette configuration.

Le credential `vm-ssh-key` doit contenir la clé privée correspondant à une clé autorisée sur la VM. L'utilisateur indiqué par `DEPLOY_VM_USER` doit pouvoir exécuter Docker sans `sudo` (être membre du groupe `docker`), et Docker Compose doit être installé sur la VM. Le pipeline exclut les fichiers `.env`, l'état Terraform et les répertoires locaux de l'archive transférée. Le fichier temporaire `.env.prod` est supprimé à la fin du pipeline.
