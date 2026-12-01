import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../application/update_providers.dart';
import '../domain/app_release.dart';

/// Blocks the app when the backend will no longer serve this build.
///
/// Wrapped around the router's content rather than checked per screen, for the
/// same reason the auth redirect lives in one place: a guard that has to be
/// remembered is a guard that a new screen ships without.
///
/// The verdict now arrives from the response headers on ordinary API traffic, so
/// this appears within one request of a floor being published rather than at the
/// next cold start. It also appears in response to a 426, which is the case that
/// matters most -- the backend has already refused the request, so there is
/// nothing useful left behind this screen.
///
/// It fails *open*. While the check is loading, and whenever it errors, the app
/// renders normally -- a phone with no signal, or a manifest that 404s during a
/// deploy, must never be the reason a business owner cannot see their books.
/// Only a definite "this version no longer works" blocks anything.
class UpdateGate extends ConsumerWidget {
  const UpdateGate({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AsyncValue<UpdateStatus> status = ref.watch(updateStatusProvider);

    final UpdateStatus? resolved = status.valueOrNull;
    if (resolved == null || !resolved.isRequired) {
      return child;
    }

    return UpdateRequiredScreen(status: resolved);
  }
}

/// The one screen a user cannot navigate away from.
///
/// Waits to be pressed rather than opening Google Play by itself: being thrown
/// into another app on launch, with no word why, reads as something gone wrong.
class UpdateRequiredScreen extends ConsumerStatefulWidget {
  const UpdateRequiredScreen({required this.status, super.key});

  final UpdateStatus status;

  @override
  ConsumerState<UpdateRequiredScreen> createState() => _UpdateRequiredScreenState();
}

class _UpdateRequiredScreenState extends ConsumerState<UpdateRequiredScreen> {
  bool _failed = false;

  Future<void> _open() async {
    final bool ok = await ref.read(openPlayStoreProvider)();
    if (mounted) setState(() => _failed = !ok);
  }

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);
    final AppRelease? release = widget.status.release;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(28),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                Icon(
                  Icons.system_update_rounded,
                  size: 56,
                  color: theme.colorScheme.primary,
                ),
                const SizedBox(height: 20),
                Text(
                  'Update Bizector to continue',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.headlineSmall,
                ),
                const SizedBox(height: 12),
                Text(
                  // Says why, not just what. "Update required" with no reason
                  // reads as an app being difficult; the real reason is that
                  // this build can no longer read Tally correctly.
                  'This version can no longer read your data correctly. '
                  'Update it on Google Play to carry on.',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
                if (release != null && release.notes.isNotEmpty) ...<Widget>[
                  const SizedBox(height: 16),
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: theme.colorScheme.surfaceContainerHighest,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(
                      release.notes,
                      style: theme.textTheme.bodySmall,
                    ),
                  ),
                ],
                const SizedBox(height: 28),
                FilledButton(
                  onPressed: _open,
                  child: const Text('Update on Google Play'),
                ),
                if (_failed) ...<Widget>[
                  const SizedBox(height: 10),
                  Text(
                    'Could not open Google Play. Open it yourself and search '
                    'for Bizector.',
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.error,
                    ),
                  ),
                ],
                const SizedBox(height: 12),
                Text(
                  'You have ${widget.status.currentVersion}',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(height: 8),
                TextButton(
                  // Re-reads rather than serving the cached answer: someone who
                  // has just installed the new build needs a way through without
                  // force-quitting the app.
                  onPressed: () => ref.invalidate(updateStatusProvider),
                  child: const Text('I have already updated'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
