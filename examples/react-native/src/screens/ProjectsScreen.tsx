import { useCallback } from 'react';
import { ActivityIndicator, FlatList, Text, View } from 'react-native';
import type { Project } from '../api';
import { useApi } from '../ApiContext';
import { Button } from '../Button';
import { styles } from '../styles';
import { useAsync } from '../useAsync';
import { formatMinor } from '../validation';

// Every data view has four states: loading, error with a way to retry, empty, and the data.
export function ProjectsScreen(props: { onNewProject: () => void; onOpenProject: (id: string) => void }) {
  const api = useApi();
  const load = useCallback((signal: AbortSignal) => api.listProjects(signal), [api]);
  const { state, reload } = useAsync<Project[]>(load);

  return (
    <View style={styles.screen}>
      <Text accessibilityRole="header" style={styles.heading}>
        Projects
      </Text>
      <Button label="New project" onPress={props.onNewProject} />
      {state.status === 'loading' && <ActivityIndicator accessibilityLabel="Loading projects" />}
      {state.status === 'error' && (
        <View accessibilityLiveRegion="polite">
          <Text accessibilityRole="alert" style={styles.error}>
            {state.message}
          </Text>
          <Button label="Try again" onPress={reload} />
        </View>
      )}
      {state.status === 'success' && state.data.length === 0 && <Text style={styles.text}>No projects yet.</Text>}
      {state.status === 'success' && state.data.length > 0 && (
        <FlatList
          data={state.data}
          keyExtractor={(item) => item.id}
          renderItem={({ item }) => (
            <Text
              accessibilityRole="link"
              accessibilityLabel={`${item.name}, budget ${formatMinor(item.budgetMinor)}`}
              onPress={() => props.onOpenProject(item.id)}
              style={[styles.text, styles.row]}
            >
              {item.name} · {formatMinor(item.budgetMinor)}
            </Text>
          )}
        />
      )}
    </View>
  );
}
