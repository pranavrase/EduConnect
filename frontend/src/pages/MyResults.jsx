import { api } from '../api'
import PercentageCalculator from '../components/PercentageCalculator'
import ResultSheet from '../components/ResultSheet'
import { LoadState, PageHeader } from '../components/ui'
import { useLoad } from '../useLoad'

export default function MyResults() {
  const { data, error } = useLoad(api.results.mine)

  return (
    <>
      <PageHeader title="My results" />
      {data ? (
        <>
          <ResultSheet results={data} />
          <PercentageCalculator rule={data.percentage_rule} />
        </>
      ) : (
        <LoadState error={error} />
      )}
    </>
  )
}
