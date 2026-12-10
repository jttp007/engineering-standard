import 'package:flutter_demo/src/deep_links.dart';
import 'package:flutter_test/flutter_test.dart';

const _id = '3f0c1a5e-8f8a-4c1e-9b7d-2a6f4e5d1c00';

void main() {
  final accepted = <String, AppRoute>{
    'standardapp://projects': const ProjectsRoute(),
    'standardapp://projects/': const ProjectsRoute(),
    'https://app.example.com/projects': const ProjectsRoute(),
    'https://app.example.com/projects/new': const NewProjectRoute(),
    'https://app.example.com/projects/$_id': const ProjectRoute(_id),
    'standardapp://projects/${_id.toUpperCase()}?utm_source=mail#top':
        const ProjectRoute(_id),
  };
  accepted.forEach((link, route) {
    test('opens $link', () {
      expect(parseDeepLink(link), route);
    });
  });

  for (final link in [
    'http://app.example.com/projects',
    'https://app.example.com.evil.test/projects',
    'https://evil.test/projects',
    'https://app.example.com@evil.test/projects',
    'https://user@app.example.com/projects',
    'https://app.example.com:8443/projects',
    'otherapp://projects',
    'javascript:alert(1)//projects',
    'standardapp://settings',
    'standardapp://projects/123',
    'standardapp://projects/$_id/delete',
    'standardapp://projects/$_id%2Fdelete',
    'standardapp://projects/new/extra',
    'not a link',
    'standardapp://projects/${'a' * 2048}',
    'standardapp://projects?ref=${'a' * 2048}',
  ]) {
    test(
      'ignores ${link.length > 80 ? '${link.substring(0, 80)}…' : link}',
      () {
        expect(parseDeepLink(link), isNull);
      },
    );
  }
}
