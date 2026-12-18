import 'package:material_ui/material_ui.dart';

/// Fades its child in and lifts it slightly the first time it is shown (app UI
/// revamp). Give cards on one screen increasing [order]s and they appear one
/// after another.
///
/// Nothing moves when the system asks for less motion: the child is simply
/// there. The stagger uses one animation with a later start, not a timer, so
/// tests can always wait until everything has settled.
class Reveal extends StatefulWidget {
  const Reveal({super.key, required this.child, this.order = 0});

  /// How long one card takes to appear.
  static const Duration duration = Duration(milliseconds: 320);

  /// How much later each next card starts.
  static const Duration step = Duration(milliseconds: 60);

  /// Cards after this many start together, so a long list does not trickle.
  static const int maxOrder = 6;

  /// How far below its place a card starts, as a share of its height.
  static const double rise = 0.04;

  final Widget child;
  final int order;

  @override
  State<Reveal> createState() => _RevealState();
}

class _RevealState extends State<Reveal> with SingleTickerProviderStateMixin {
  late final int _order = widget.order.clamp(0, Reveal.maxOrder);
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: Reveal.duration + Reveal.step * _order,
  );
  late final Animation<double> _shown = CurvedAnimation(
    parent: _controller,
    curve: Interval(
      (Reveal.step * _order).inMicroseconds /
          _controller.duration!.inMicroseconds,
      1,
      curve: Curves.easeOutCubic,
    ),
  );
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) {
      return;
    }
    _started = true;
    if (MediaQuery.disableAnimationsOf(context)) {
      _controller.value = 1;
    } else {
      _controller.forward();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return FadeTransition(
      opacity: _shown,
      child: SlideTransition(
        position: Tween(
          begin: const Offset(0, Reveal.rise),
          end: Offset.zero,
        ).animate(_shown),
        child: widget.child,
      ),
    );
  }
}
