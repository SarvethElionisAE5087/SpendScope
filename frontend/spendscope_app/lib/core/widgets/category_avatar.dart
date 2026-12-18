import 'package:material_ui/material_ui.dart';

/// Material icons by the names the backend stores for categories.
///
/// Flutter removes icons an app does not reference, so names are mapped to
/// constants here rather than looked up at run time. Unknown names fall back to
/// a generic icon.
abstract final class CategoryIcons {
  static const Map<String, IconData> byName = {
    // The default set (backend/app/services/category_service.py).
    'restaurant': Icons.restaurant,
    'shopping_cart': Icons.shopping_cart,
    'directions_bus': Icons.directions_bus,
    'local_gas_station': Icons.local_gas_station,
    'home': Icons.home,
    'bolt': Icons.bolt,
    'smartphone': Icons.smartphone,
    'shopping_bag': Icons.shopping_bag,
    'local_hospital': Icons.local_hospital,
    'school': Icons.school,
    'movie': Icons.movie,
    'flight': Icons.flight,
    'spa': Icons.spa,
    'shield': Icons.shield,
    'account_balance': Icons.account_balance,
    'volunteer_activism': Icons.volunteer_activism,
    'receipt_long': Icons.receipt_long,
    'category': Icons.category,
    'payments': Icons.payments,
    'laptop': Icons.laptop,
    'storefront': Icons.storefront,
    'savings': Icons.savings,
    'currency_exchange': Icons.currency_exchange,
    'redeem': Icons.redeem,
    // Extra choices for new categories.
    'pets': Icons.pets,
    'fitness_center': Icons.fitness_center,
    'child_care': Icons.child_care,
    'coffee': Icons.coffee,
    'local_taxi': Icons.local_taxi,
    'sports_esports': Icons.sports_esports,
    'build': Icons.build,
    'card_giftcard': Icons.card_giftcard,
  };

  static IconData of(String? name) => byName[name] ?? Icons.category;
}

/// Colours offered for new categories ("#RRGGBB", as the API stores them).
const List<String> categoryColorChoices = [
  '#F4511E',
  '#4CAF50',
  '#1E88E5',
  '#6D4C41',
  '#5E35B1',
  '#F9A825',
  '#00ACC1',
  '#D81B60',
  '#E53935',
  '#3949AB',
  '#8E24AA',
  '#00897B',
];

Color? colorFromHex(String? hex) {
  if (hex == null || hex.length != 7) {
    return null;
  }
  final value = int.tryParse(hex.substring(1), radix: 16);
  return value == null ? null : Color(0xFF000000 | value);
}

/// A category's icon on its colour, in a rounded square. Decorative: the
/// category name always appears next to it, so screen readers skip it.
class CategoryAvatar extends StatelessWidget {
  const CategoryAvatar({super.key, this.icon, this.color, this.size = 40});

  final String? icon;
  final String? color;
  final double size;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final background = colorFromHex(color) ?? scheme.secondaryContainer;
    final foreground =
        ThemeData.estimateBrightnessForColor(background) == Brightness.dark
        ? Colors.white
        : Colors.black;
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(size * 0.32),
        ),
        child: Icon(
          CategoryIcons.of(icon),
          size: size * 0.55,
          color: foreground,
        ),
      ),
    );
  }
}
