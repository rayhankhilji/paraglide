import ParaglideCore
import Testing
@testable import ParaglideApp

/// Onboarding's Configure manually list offers every built-in key provider. A
/// hard-coded copy of the list can leave one out (DeepSeek, once), and its key
/// and model fields then never show.

@MainActor
@Test func everyKeyProviderCanBeConfiguredManuallyInOnboarding() {
    let offered = Set(OnboardingView.manualProviders.map(\.value))
    for provider in BrainLaunch.providers where provider.keyAccount != nil {
        #expect(offered.contains(provider.name), "\(provider.name) is missing from Configure manually")
    }
}

@MainActor
@Test func configureManuallyOffersDeepSeek() {
    #expect(OnboardingView.manualProviders.contains { $0.value == "DeepSeek" && $0.title == "DeepSeek" })
}

@MainActor
@Test func everyManualChoiceIsAKnownProvider() {
    let known = Set(BrainLaunch.providers.map(\.name))
    for choice in OnboardingView.manualProviders {
        #expect(known.contains(choice.value), "\(choice.value) is not in BrainLaunch.providers")
    }
}
