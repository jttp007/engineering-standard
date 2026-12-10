/// Deep links are untrusted input: any app or web page can open one. Accept
/// only the schemes and hosts the app owns, only known routes, and IDs in the
/// expected shape. A link only opens a screen; it never performs an action.
library;

sealed class AppRoute {
  const AppRoute();
}

final class ProjectsRoute extends AppRoute {
  const ProjectsRoute();

  @override
  bool operator ==(Object other) => other is ProjectsRoute;

  @override
  int get hashCode => 0;
}

final class NewProjectRoute extends AppRoute {
  const NewProjectRoute();

  @override
  bool operator ==(Object other) => other is NewProjectRoute;

  @override
  int get hashCode => 1;
}

final class ProjectRoute extends AppRoute {
  const ProjectRoute(this.id);

  final String id;

  @override
  bool operator ==(Object other) => other is ProjectRoute && other.id == id;

  @override
  int get hashCode => id.hashCode;
}

const _appScheme = 'standardapp';
// Universal links (iOS) and App Links (Android) on a domain the app verifies.
const _linkHost = 'app.example.com';
final _uuid = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
  caseSensitive: false,
);

AppRoute? parseDeepLink(String raw) {
  if (raw.length > 2048) return null;
  final uri = Uri.tryParse(raw);
  if (uri == null || uri.userInfo.isNotEmpty || uri.hasPort) return null;
  final List<String> segments;
  if (uri.scheme == 'https' && uri.host == _linkHost) {
    segments = uri.pathSegments;
  } else if (uri.scheme == _appScheme) {
    // standardapp://projects/<id>: the "host" is the first segment.
    segments = [uri.host, ...uri.pathSegments];
  } else {
    return null;
  }
  // pathSegments are decoded, so %2F becomes "/" inside one segment, which
  // the UUID check below rejects.
  return switch (segments.where((segment) => segment.isNotEmpty).toList()) {
    ['projects'] => const ProjectsRoute(),
    ['projects', 'new'] => const NewProjectRoute(),
    ['projects', final id] when _uuid.hasMatch(id) => ProjectRoute(
      id.toLowerCase(),
    ),
    _ => null,
  };
}
