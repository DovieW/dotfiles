# Optional Chrome theme

`github-dark-default.crx` is the signed package built from the [Browser Mods theme manifest](https://github.com/DovieW/browser-mods/blob/master/themes/github-dark-default/manifest.json). Chrome can install it when the user opens its local file URL and confirms the installation. The Browser Mods policy permits that exact file and leaves theme selection to the user.

Run `dotfiles browser-mods apply` to refresh the policy. To update the package, increment the theme version and pack only the theme folder using Chrome and the existing theme signing key. Keep the signing key outside the checkout.
