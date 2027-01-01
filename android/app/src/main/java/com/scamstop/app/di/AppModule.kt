package com.scamstop.app.di

import android.content.Context
import androidx.room.Room
import com.google.gson.Gson
import com.scamstop.app.BuildConfig
import com.scamstop.app.data.AppPreferencesRepository
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.EvidenceRepository
import com.scamstop.app.data.LocalCheckRepository
import com.scamstop.app.data.RoomAppPreferencesRepository
import com.scamstop.app.data.evidence.AndroidImageForensicsLoader
import com.scamstop.app.data.evidence.AndroidScreenshotImporter
import com.scamstop.app.data.evidence.ImageForensicsLoader
import com.scamstop.app.data.evidence.ScreenshotImporter
import com.scamstop.app.data.local.AppDatabase
import com.scamstop.app.data.local.AppStateDao
import com.scamstop.app.data.local.CheckHistoryDao
import com.scamstop.app.data.local.EvidenceDao
import com.scamstop.app.data.remote.AuthRepository
import com.scamstop.app.data.remote.CheckRemoteGateway
import com.scamstop.app.data.remote.EvidenceRemoteGateway
import com.scamstop.app.data.remote.ImageForensicsApi
import com.scamstop.app.data.remote.ImageForensicsServerConfig
import com.scamstop.app.data.remote.PreferenceImageForensicsServerConfig
import com.scamstop.app.data.remote.RemoteAuthRepository
import com.scamstop.app.data.remote.RetrofitRemoteGateway
import com.scamstop.app.data.remote.ScamStopApi
import com.scamstop.app.data.sync.CheckSyncProcessor
import com.scamstop.app.data.sync.EvidenceSyncProcessor
import com.scamstop.app.data.sync.SyncScheduler
import com.scamstop.app.data.sync.WorkManagerSyncScheduler
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import java.util.concurrent.TimeUnit
import javax.inject.Named
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

@Module
@InstallIn(SingletonComponent::class)
abstract class BindingsModule {
    @Binds
    abstract fun bindPreferences(impl: RoomAppPreferencesRepository): AppPreferencesRepository

    @Binds
    abstract fun bindCheckRepository(impl: LocalCheckRepository): CheckRepository

    @Binds
    abstract fun bindEvidenceRepository(impl: LocalCheckRepository): EvidenceRepository

    @Binds
    abstract fun bindImageForensicsLoader(impl: AndroidImageForensicsLoader): ImageForensicsLoader

    @Binds
    abstract fun bindImageForensicsServerConfig(
        impl: PreferenceImageForensicsServerConfig,
    ): ImageForensicsServerConfig

    @Binds
    abstract fun bindSyncScheduler(impl: WorkManagerSyncScheduler): SyncScheduler

    @Binds
    abstract fun bindEvidenceGateway(impl: RetrofitRemoteGateway): EvidenceRemoteGateway

    @Binds
    abstract fun bindCheckGateway(impl: RetrofitRemoteGateway): CheckRemoteGateway
}

@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): AppDatabase =
        Room.databaseBuilder(context, AppDatabase::class.java, "scamstop.db")
            .addMigrations(AppDatabase.MIGRATION_1_2, AppDatabase.MIGRATION_2_3)
            .build()

    @Provides
    fun provideCheckHistoryDao(db: AppDatabase): CheckHistoryDao = db.checkHistoryDao()

    @Provides
    fun provideEvidenceDao(db: AppDatabase): EvidenceDao = db.evidenceDao()

    @Provides
    fun provideAppStateDao(db: AppDatabase): AppStateDao = db.appStateDao()

    @Provides
    fun provideDefaultDispatcher(): CoroutineDispatcher = Dispatchers.Default

    @Provides
    @Singleton
    fun provideGson(): Gson = Gson()

    @Provides
    @Singleton
    fun provideOkHttpClient(): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .callTimeout(45, TimeUnit.SECONDS)
        if (BuildConfig.DEBUG) {
            // BASIC logs method/URL/status only; never bodies (tokens, message text, evidence).
            builder.addInterceptor(
                HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC },
            )
        }
        return builder.build()
    }

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient, gson: Gson): Retrofit {
        // Release builds ship without a backend: keep Retrofit constructible on an RFC 2606
        // .invalid host and let SyncScheduler stay idle when BACKEND_CONFIGURED is false.
        val configured = BuildConfig.API_BASE_URL.takeIf { it.isNotBlank() } ?: "https://backend.invalid/"
        val baseUrl = if (configured.endsWith("/")) configured else "$configured/"
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create(gson))
            .build()
    }

    @Provides
    @Singleton
    fun provideApi(retrofit: Retrofit): ScamStopApi = retrofit.create(ScamStopApi::class.java)

    @Provides
    @Singleton
    @Named("imageForensics")
    fun provideImageForensicsRetrofit(gson: Gson): Retrofit {
        val configured = BuildConfig.IMAGE_FORENSICS_BASE_URL
            .takeIf { it.isNotBlank() } ?: "https://backend.invalid/"
        val baseUrl = if (configured.endsWith("/")) configured else "$configured/"
        val builder = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(120, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .callTimeout(130, TimeUnit.SECONDS)
        if (BuildConfig.DEBUG) {
            builder.addInterceptor(
                HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC },
            )
        }
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(builder.build())
            .addConverterFactory(GsonConverterFactory.create(gson))
            .build()
    }

    @Provides
    @Singleton
    fun provideImageForensicsApi(
        @Named("imageForensics") retrofit: Retrofit,
    ): ImageForensicsApi = retrofit.create(ImageForensicsApi::class.java)

    @Provides
    @Singleton
    fun provideAuthRepository(api: ScamStopApi, stateDao: AppStateDao): AuthRepository =
        RemoteAuthRepository(api = api, stateDao = stateDao)

    @Provides
    @Singleton
    fun provideScreenshotImporter(
        @ApplicationContext context: Context,
        evidenceDao: EvidenceDao,
        scheduler: SyncScheduler,
    ): ScreenshotImporter = AndroidScreenshotImporter(
        context = context,
        evidenceDao = evidenceDao,
        scheduler = scheduler,
        dispatcher = Dispatchers.IO,
    )

    @Provides
    @Singleton
    fun provideEvidenceSyncProcessor(
        dao: EvidenceDao,
        gateway: EvidenceRemoteGateway,
    ): EvidenceSyncProcessor = EvidenceSyncProcessor(dao = dao, gateway = gateway)

    @Provides
    @Singleton
    fun provideCheckSyncProcessor(
        dao: CheckHistoryDao,
        gateway: CheckRemoteGateway,
        evidenceDao: EvidenceDao,
    ): CheckSyncProcessor = CheckSyncProcessor(
        dao = dao,
        gateway = gateway,
        evidenceRemoteId = { localId -> evidenceDao.getById(localId)?.remoteId },
    )
}
