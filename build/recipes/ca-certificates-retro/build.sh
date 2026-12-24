# Runs inside Ubuntu 10.04. Splits the bundle into one file per certificate,
# which is what update-ca-certificates works with.
. /work/lib.sh
BUNDLE="$(ls "$SRC"/cacert-*.pem)"
CERTS="$ROOT/usr/share/ca-certificates/retro"
install -D -m 644 "$BUNDLE" "$ROOT/usr/share/retro-certificates/ca-bundle.crt"
mkdir -p "$CERTS" "$ROOT/usr/share/doc/$NAME"

# In the bundle, each certificate follows its name and a line of equals signs.
perl -e '
    my ($dir, $previous, $name, $text, %seen) = (shift, "", "", "");
    while (<STDIN>) {
        if (/^=+$/) { ($name = $previous) =~ s/[^A-Za-z0-9.-]+/_/g; $name =~ s/^_+|_+$//g }
        if (/^-----BEGIN CERTIFICATE-----/ .. /^-----END CERTIFICATE-----/) { $text .= $_ }
        if (/^-----END CERTIFICATE-----/) {
            my $file = $name . ($seen{$name}++ ? "_$seen{$name}" : "") . ".crt";
            open my $out, ">", "$dir/$file" or die "$file: $!";
            print $out $text;
            close $out;
            $text = "";
        }
        chomp($previous = $_);
    }
' "$CERTS" < "$BUNDLE"

# Compare the counts, and make sure Lucid can read every one of them.
expected="$(grep -c 'BEGIN CERTIFICATE' "$BUNDLE")"
actual="$(ls "$CERTS" | wc -l)"
[ "$expected" = "$actual" ] || { echo "expected $expected certificates, got $actual"; exit 1; }
for cert in "$CERTS"/*.crt; do
    openssl x509 -in "$cert" -noout -hash >/dev/null || { echo "unreadable: $cert"; exit 1; }
done
echo "$actual certificates"

cat > "$ROOT/usr/share/doc/$NAME/copyright" <<'TEXT'
The certificates come from Mozilla's CA Certificate Program, extracted by the
curl project: https://curl.se/docs/caextract.html
They are licensed under the Mozilla Public License, version 2.0:
https://mozilla.org/MPL/2.0/
TEXT
make_deb
