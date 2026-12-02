/// Choices offered during onboarding, keyed by the value the backend stores.
///
/// India comes first (decision D-15). The lists are short on purpose for the
/// MVP; a value saved earlier that is not listed is still shown (see
/// [withCurrent]).
abstract final class RegionOptions {
  static const Map<String, String> currencies = {
    'INR': 'Indian rupee (INR)',
    'USD': 'US dollar (USD)',
    'EUR': 'Euro (EUR)',
    'GBP': 'British pound (GBP)',
    'AED': 'UAE dirham (AED)',
    'SGD': 'Singapore dollar (SGD)',
    'AUD': 'Australian dollar (AUD)',
    'CAD': 'Canadian dollar (CAD)',
  };

  /// The locale decides how numbers and dates are written, for example
  /// 1,00,000 in India and 100,000 elsewhere. The app's text stays English.
  static const Map<String, String> formats = {
    'en-IN': 'India (1,00,000.00)',
    'en-US': 'United States (100,000.00)',
    'en-GB': 'United Kingdom (100,000.00)',
  };

  static const Map<String, String> timeZones = {
    'Asia/Kolkata': 'India (Asia/Kolkata)',
    'Asia/Dubai': 'UAE (Asia/Dubai)',
    'Asia/Singapore': 'Singapore (Asia/Singapore)',
    'Europe/London': 'United Kingdom (Europe/London)',
    'America/New_York': 'US Eastern (America/New_York)',
    'America/Los_Angeles': 'US Pacific (America/Los_Angeles)',
    'Australia/Sydney': 'Australia Eastern (Australia/Sydney)',
    'UTC': 'UTC',
  };

  /// [options] plus [current] if it is not one of them.
  static Map<String, String> withCurrent(
    Map<String, String> options,
    String? current,
  ) => current == null || options.containsKey(current)
      ? options
      : {...options, current: current};
}
