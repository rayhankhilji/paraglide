# Homebrew cask template. The Release workflow fills in `version`, `sha256` (of
# EcoGPT.dmg, as listed in SHA256SUMS) and the repository it runs in, and
# attaches the result to the release. The zeros below never match a real
# download, so a cask that was not filled in installs nothing.
cask "ecogpt" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/rayhankhilji/gpt-/releases/download/v#{version}/EcoGPT.dmg",
      verified: "github.com/rayhankhilji/gpt-/"
  name "EcoGPT"
  desc "EcoGPT with Paraglide, an assistant that works the apps on your screen"
  homepage "https://ecogpt.com/"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on arch: :arm64
  depends_on macos: ">= :sonoma"

  app "EcoGPT.app"

  zap trash: [
    "~/.config/paraglide",
    "~/.paraglide",
    "~/Library/Application Support/EcoGPT",
    "~/Library/Caches/com.ecogpt.desktop",
    "~/Library/Logs/EcoGPT",
    "~/Library/Preferences/com.ecogpt.desktop.plist",
    "~/Library/Saved Application State/com.ecogpt.desktop.savedState",
  ]

  caveats <<~EOS
    If macOS blocks EcoGPT the first time you open it, open
    System Settings > Privacy & Security and click Open Anyway.
  EOS
end
