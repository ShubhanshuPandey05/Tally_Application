import 'package:flutter/material.dart';

/// What a notification looks like when it arrives with the app open.
///
/// Android draws nothing by itself while the app is in front: the message is
/// handed to the app instead. Without this, an announcement sent to somebody
/// looking at their dashboard simply vanishes, and the sender's history says it
/// was delivered.
///
/// A snack bar rather than a dialog. It is news, not a question, and it must
/// never stop somebody halfway through typing an entry.
SnackBar inAppNotice({String? title, String? body, VoidCallback? onOpen}) {
  final String heading = (title ?? '').trim();
  final String text = (body ?? '').trim();
  return SnackBar(
    // Long enough to read two lines; a message worth sending is worth that.
    duration: const Duration(seconds: 6),
    content: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        if (heading.isNotEmpty)
          Text(heading, style: const TextStyle(fontWeight: FontWeight.w600)),
        if (text.isNotEmpty) ...<Widget>[
          if (heading.isNotEmpty) const SizedBox(height: 2),
          Text(text),
        ],
      ],
    ),
    action: onOpen == null ? null : SnackBarAction(label: 'Open', onPressed: onOpen),
  );
}
