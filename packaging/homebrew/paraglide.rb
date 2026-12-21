# Homebrew cask template, filled at release: the Release workflow sets `version`
# and `sha256` (the SHA-256 of Paraglide-macOS.dmg as listed in SHA256SUMS) and
# attaches the filled paraglide.rb to the release. The zero placeholder below
# never matches a real download, so an unfilled cask fails closed.
cask "paraglide" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/rayhankhilji/gpt-/releases/download/v#{version}/Paraglide-macOS.dmg",
      verified: "github.com/rayhankhilji/gpt-/"
  name "Paraglide"
  desc "Open-source voice and screen agent that clicks and types in your apps"
  homepage "https://paraglide.run/"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on arch: :arm64
  depends_on macos: ">= :sonoma"

  app "Paraglide.app"

  zap trash: [
    "~/.config/paraglide",
    "~/.paraglide",
    "~/Library/Application Support/Paraglide",
    "~/Library/Logs/Paraglide",
    "~/Library/Preferences/ai.paraglide.app.plist",
  ]

  caveats <<~EOS
    Paraglide is not notarized yet. The first time you open it, macOS blocks it:
    open System Settings > Privacy & Security and click Open Anyway.
  EOS
end
