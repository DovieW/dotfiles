# Database checks on WSL and Kubuntu

The Linux profiles install dbvr, libsecret-tools and db-check. The JDBC setup
downloads pinned Oracle and Informix driver libraries from Maven Central and checks
SHA-256 before registering them in the default DBeaver workspace. Revisit the
manifest when drivers change or a vendor issues an update. Review custom driver
libraries before changing versions. Close DBeaver before updating its workspace.
The installer keeps a local backup of drivers.xml on change and leaves data
sources alone. No connections, accounts or passwords are provisioned by Git.

Create a local JDBC URL profile in the General project with the appropriate driver.
The default names are oracle-prod and informix-prod. Use --profile NAME for
another target. Check the profile destination before enrollment.

| Task | Example |
|---|---|
| Prompt once without storing credentials | `db-check oracle` |
| Verify and enroll | `db-check oracle --save` |
| Verify the saved entry | `db-check oracle --saved` |
| Replace a password | `db-check oracle --save` |
| Remove an entry | `db-check oracle --forget` |
| Find candidate views by keyword | `db-check oracle --saved --views product,stock` |
| Check read access without fetching rows | `db-check oracle --saved --view DEMO.ITEMS` |

Substitute informix for oracle to use the other driver. Confirm local policy
permits storing the account in the desktop keyring. Enrollment uses the default
Secret Service collection. Keep it locked when unattended. An unlocked keyring
can be used by applications in the same desktop session. No plaintext fallback
is provided. A JDBC URL change requires re-enrollment. Commands send dbvr
arguments through an anonymous memory file. Do not enable credential logging.

View discovery is capped at 50 candidate names. Visibility in a metadata catalog
does not establish SELECT permission. The zero-row check tests the selected
object only. It cannot certify read-only privileges or access to individual rows.
Use a database role with server-enforced read-only grants for read-only work.
