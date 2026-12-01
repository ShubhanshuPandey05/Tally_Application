import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../auth/application/auth_controller.dart';
import '../../auth/domain/app_user.dart';
import '../domain/legal_documents.dart';
import 'legal_screen.dart';

/// How to have an account deleted, and the email that asks for it.
///
/// An email rather than a button that deletes: it takes a whole business's
/// books with it, so a person confirms who is asking first. Google Play
/// requires the request to be startable from inside the app.
class DeleteAccountScreen extends ConsumerWidget {
  const DeleteAccountScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppUser? user = ref.watch(authControllerProvider).user;
    return LegalScreen(
      document: accountDeletion,
      action: FilledButton(
        onPressed: () => _email(context, user),
        child: const Text('Email your request'),
      ),
    );
  }

  Future<void> _email(BuildContext context, AppUser? user) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    bool opened = false;
    try {
      opened = await launchUrl(deletionRequestEmail(
        business: user?.orgName ?? '',
        email: user?.email ?? '',
      ));
    } on PlatformException {
      opened = false;
    }
    if (!opened) {
      messenger.showSnackBar(
        const SnackBar(
          content: Text(
            'No email app found. Write to ${LegalDetails.contactEmail}.',
          ),
        ),
      );
    }
  }
}

/// The request, ready to send.
///
/// Encoded by hand: [Uri]'s own query encoding writes a space as `+`, and mail
/// apps show that plus sign to the person reading it.
Uri deletionRequestEmail({required String business, required String email}) {
  final String subject = Uri.encodeComponent('Delete my account');
  final String body = Uri.encodeComponent(
    'Please delete my Bizector account.\n\n'
    'Business name: $business\n'
    'Sign-in email: $email\n'
    'Mobile number: \n'
    'Delete now, or when my subscription ends: \n\n'
    'I understand that nothing paid is refunded and that this cannot be undone.\n',
  );
  return Uri.parse('mailto:${LegalDetails.contactEmail}?subject=$subject&body=$body');
}
