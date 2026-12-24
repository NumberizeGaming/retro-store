#!/bin/bash
# Add your own packages to the retro-extras component.
#   add-deb.sh <release> file.deb [file.deb ...] [file.dsc ...]
#
# Files are given as .deb (checked for old-release compatibility first) or .dsc
# (source package; publish it when the licence, such as the GPL, asks for it).
. "$(dirname "$(readlink -f "$0")")/lib.sh"
[ $# -ge 2 ] || die "usage: add-deb.sh <release> <file.deb|file.dsc> ..."

RELEASE="$1"; shift
FILES=()
for f in "$@"; do
    # This runs a second time as the repository account, which may not be able to
    # look into the folder. So only root can tell that a file does not exist.
    [ -e "$f" ] || [ "$(id -u)" != 0 ] || die "there is no file $f"
    FILES+=("$(readlink -m "$f")")
done
as_repo_user "$RELEASE" "${FILES[@]}"

for f in "${FILES[@]}"; do
    [ -r "$f" ] || die "$RETRO_REPO_USER cannot read $f (try copying it to /tmp)"
    case "$f" in
        *.deb) ;;
        *.dsc) ;;
        *) die "$f is neither a .deb nor a .dsc" ;;
    esac
done

# Check everything before adding anything.
DEBS=(); for f in "${FILES[@]}"; do [[ "$f" == *.deb ]] && DEBS+=("$f"); done
[ "${#DEBS[@]}" -eq 0 ] || "$CODE_DIR/scripts/check-deb.py" "$RELEASE" "${DEBS[@]}" ||
    die "nothing was added"

for f in "${FILES[@]}"; do
    case "$f" in
        *.deb) repo -C retro-extras includedeb "$RELEASE" "$f" ;;
        *.dsc) repo -C retro-extras -S misc -P optional includedsc "$RELEASE" "$f" ;;
    esac
done
say "Published. The storefront picks this up by itself within a few seconds."
